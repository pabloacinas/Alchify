"""Tenant-scoped floor plans, transactional metadata and private image assets."""
from __future__ import annotations

import io
import logging
import warnings
from pathlib import Path
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from sqlalchemy import select

from alchify.api.schemas.planos import PlanoGuardar
from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Mesa, Ubicacion
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant.runtime import _resource_reader

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_TYPES = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "WEBP": ("webp", "image/webp")}


def table_width(capacity: int) -> int:
    return 104 if capacity <= 2 else 126 if capacity <= 4 else 158 if capacity <= 6 else 186


def _invalid(message):
    raise ReservationDomainError("plano_invalido", message)


def validate_image(raw: bytes) -> tuple[str, str]:
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        _invalid("La imagen debe ocupar como máximo 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in IMAGE_TYPES:
                    _invalid("Importa una imagen PNG, JPEG o WebP.")
                width, height = image.size
                if width < 1 or height < 1 or max(width, height) > 8192 or width * height > 32_000_000:
                    _invalid("La imagen supera las dimensiones permitidas (8192 px y 32 megapíxeles).")
                if getattr(image, "n_frames", 1) != 1:
                    _invalid("El plano debe ser una imagen estática.")
                kind = IMAGE_TYPES[image.format]
                image.verify()
            # Verify headers and actual pixel decoding, including truncated JPEGs.
            with Image.open(io.BytesIO(raw)) as image:
                image.load()
        return kind
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ReservationDomainError("plano_invalido", "La imagen está dañada o no es válida.") from error


def _location(session, location_id: str, *, lock=False):
    query = select(Ubicacion).where(Ubicacion.restaurant_id == Config.RESTAURANT_ID, Ubicacion.id == location_id)
    if lock:
        query = query.with_for_update()
    location = session.execute(query).scalar_one_or_none()
    if location is None:
        raise ReservationDomainError("ubicacion_no_encontrada", "La zona no existe.")
    return location


def _tables(session, location_id: str):
    return session.execute(select(Mesa).where(
        Mesa.restaurant_id == Config.RESTAURANT_ID, Mesa.ubicacion_id == location_id, Mesa.activa.is_(True),
    ).order_by(Mesa.id)).scalars().all()


def _overlaps(a, b):
    return a[0] < b[0] + b[2] and a[0] + a[2] > b[0] and a[1] < b[1] + 92 and a[1] + 92 > b[1]


def _summary(location, tables):
    width, height = location.plano_ancho, location.plano_alto
    placed, positions = [], {}
    for table in tables:
        if table.plano_x is not None and table.plano_y is not None:
            x = min(max(0, table.plano_x), width - table_width(table.capacidad))
            y = min(max(0, table.plano_y), height - 92)
            positions[table.pk] = {"pk": table.pk, "x": x, "y": y}
            placed.append((x, y, table_width(table.capacidad)))
    columns = max(1, (width - 32) // 202)
    for table in tables:
        if table.pk in positions:
            continue
        for slot in range(10000):
            x, y = 24 + (slot % columns) * 202, 24 + (slot // columns) * 108
            candidate = (x, y, table_width(table.capacidad))
            if y + 92 > 10000:
                _invalid("No quedan posiciones libres en el lienzo.")
            if not any(_overlaps(candidate, other) for other in placed):
                placed.append(candidate)
                positions[table.pk] = {"pk": table.pk, "x": x, "y": y}
                height = max(height, y + 116)
                break
    return {
        "ubicacion_id": location.id, "version": location.plano_version,
        "ancho": width, "alto": min(10000, height),
        "posiciones": [positions[table.pk] for table in tables], "tiene_fondo": bool(location.plano_fondo),
    }


def get_plan(location_id: str):
    with get_db_session() as session:
        return _summary(_location(session, location_id), _tables(session, location_id))


def _local(path: str) -> Path:
    root = Path(Config.RESTAURANT_ASSETS_DIR).resolve()
    target = (root / path).resolve()
    if root not in target.parents:
        _invalid("La ruta del fondo no es válida.")
    return target


def _write(path: str, raw: bytes, content_type: str):
    if Config.RESTAURANT_ASSETS_DIR:
        target = _local(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    else:
        from google.cloud import storage
        storage.Client().bucket(Config.RESTAURANT_ASSETS_BUCKET).blob(path).upload_from_string(
            raw, content_type=content_type, if_generation_match=0,
        )


def _cleanup(path: str | None):
    if not path:
        return
    try:
        if Config.RESTAURANT_ASSETS_DIR:
            _local(path).unlink(missing_ok=True)
        else:
            from google.cloud import storage
            from google.api_core.exceptions import NotFound
            try:
                storage.Client().bucket(Config.RESTAURANT_ASSETS_BUCKET).blob(path).delete()
            except NotFound:
                pass
    except Exception:
        # A cleanup failure must never turn an already committed save into an error.
        logger.exception("No se pudo limpiar un fondo de plano del restaurante %s", Config.RESTAURANT_ID)


def save_plan(location_id: str, payload: PlanoGuardar, image: bytes | None = None):
    if image is not None and payload.quitar_fondo:
        _invalid("No se puede importar y quitar el fondo a la vez.")
    image_type = validate_image(image) if image is not None else None
    new_path, old_path = None, None
    try:
        with get_db_session() as session:
            location = _location(session, location_id, lock=True)
            if location.plano_version != payload.version:
                raise ReservationDomainError("conflicto_concurrencia", "El plano o el inventario ha cambiado. Recarga antes de guardar.")
            tables = _tables(session, location_id)
            by_id = {table.pk: table for table in tables}
            ids = [position.pk for position in payload.posiciones]
            if len(ids) != len(set(ids)) or set(ids) != set(by_id):
                _invalid("Las posiciones deben incluir exactamente las mesas activas de esta zona.")
            for position in payload.posiciones:
                table = by_id[position.pk]
                if position.x + table_width(table.capacidad) > payload.ancho or position.y + 92 > payload.alto:
                    _invalid("Las mesas deben quedar dentro del lienzo.")
                table.plano_x, table.plano_y = position.x, position.y
            old_path = location.plano_fondo
            if image_type is not None:
                extension, content_type = image_type
                new_path = f"floor-plans/{Config.RESTAURANT_ID}/{uuid4().hex}.{extension}"
                try:
                    _write(new_path, image, content_type)
                except Exception as error:
                    raise RuntimeError("No se pudo almacenar el fondo del plano.") from error
                location.plano_fondo, location.plano_fondo_tipo = new_path, content_type
            elif payload.quitar_fondo:
                location.plano_fondo = location.plano_fondo_tipo = None
            location.plano_ancho, location.plano_alto = payload.ancho, payload.alto
            location.plano_version += 1
            session.flush()
            result = _summary(location, tables)
    except Exception:
        _cleanup(new_path)
        raise
    if old_path and (new_path or payload.quitar_fondo):
        _cleanup(old_path)
    return result


def get_background(location_id: str, version: int | None = None):
    with get_db_session() as session:
        location = _location(session, location_id)
        if version is not None and location.plano_version != version:
            raise ReservationDomainError("conflicto_concurrencia", "El plano cambió mientras se cargaba la imagen. Recarga el plano.")
        path, content_type = location.plano_fondo, location.plano_fondo_tipo
    if not path:
        raise ReservationDomainError("plano_fondo_no_encontrado", "La zona no tiene imagen de fondo.")
    try:
        return _resource_reader()(path), content_type
    except Exception as error:
        raise RuntimeError("No se pudo obtener el fondo del plano.") from error
