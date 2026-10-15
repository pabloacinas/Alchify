"""Tenant-scoped floor plans, transactional metadata and private image assets."""
from __future__ import annotations

import io
import logging
import warnings
from math import ceil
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
from alchify.restaurant.floor_geometry import default_chairs, geometry_bounds, table_width, valid_chairs

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_TYPES = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "WEBP": ("webp", "image/webp")}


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
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def _summary(location, tables):
    width, height = location.plano_ancho, location.plano_alto
    placed, positions = [], {}
    for table in tables:
        chairs = table.plano_sillas if table.plano_sillas is not None else default_chairs(table.capacidad)
        bounds = geometry_bounds(table.capacidad, table.plano_rotacion, chairs)
        left, top, right, bottom = bounds
        if max(0, -left) + right > width or max(0, -top) + bottom > 10000:
            _invalid("La mesa y sus sillas no caben en el lienzo.")
        height = max(height, max(0, -top) + bottom)
        if table.plano_x is not None and table.plano_y is not None:
            x = min(max(0, -left, table.plano_x), width - right)
            y = min(max(0, -top, table.plano_y), height - bottom)
            positions[table.pk] = {"pk": table.pk, "x": x, "y": y, "rotacion": table.plano_rotacion, "sillas": chairs}
            placed.append((x + left, y + top, x + right, y + bottom))
    columns = max(1, (width - 32) // 230)
    for table in tables:
        if table.pk in positions:
            continue
        chairs = table.plano_sillas if table.plano_sillas is not None else default_chairs(table.capacidad)
        left, top, right, bottom = geometry_bounds(table.capacidad, table.plano_rotacion, chairs)
        for slot in range(10000):
            x = max(24, -left) + (slot % columns) * 230
            y = max(26, -top) + (slot // columns) * 148
            candidate = (x + left, y + top, x + right, y + bottom)
            if y + bottom > 10000:
                _invalid("No quedan posiciones libres en el lienzo.")
            if x + right > width:
                continue
            if not any(_overlaps(candidate, other) for other in placed):
                placed.append(candidate)
                positions[table.pk] = {"pk": table.pk, "x": x, "y": y, "rotacion": table.plano_rotacion, "sillas": chairs}
                height = max(height, y + bottom + 24)
                break
        else:
            _invalid("No quedan posiciones libres en el lienzo.")
    return {
        "ubicacion_id": location.id, "version": location.plano_version,
        "ancho": width, "alto": min(10000, ceil(height)),
        "posiciones": [positions[table.pk] for table in tables], "tiene_fondo": bool(location.plano_fondo),
        "fondo_ancho": location.plano_fondo_ancho, "fondo_alto": location.plano_fondo_alto,
        "fondo_x": location.plano_fondo_x, "fondo_y": location.plano_fondo_y,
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
            background_width, background_height = location.plano_fondo_ancho, location.plano_fondo_alto
            if "fondo_ancho" in payload.model_fields_set:
                background_width, background_height = payload.fondo_ancho, payload.fondo_alto
            if payload.quitar_fondo:
                background_width = background_height = None
            if background_width is not None:
                if image is None and not location.plano_fondo:
                    _invalid("Importa una imagen antes de configurar su tamaño.")
            for axis in ("x", "y"):
                value = getattr(payload, "fondo_" + axis)
                if payload.quitar_fondo:
                    value = 0
                if value is not None:
                    setattr(location, "plano_fondo_" + axis, value)
            tables = _tables(session, location_id)
            by_id = {table.pk: table for table in tables}
            ids = [position.pk for position in payload.posiciones]
            if len(ids) != len(set(ids)) or set(ids) != set(by_id):
                _invalid("Las posiciones deben incluir exactamente las mesas activas de esta zona.")
            for position in payload.posiciones:
                table = by_id[position.pk]
                rotation = table.plano_rotacion if position.rotacion is None else position.rotacion
                custom = table.plano_sillas
                if "sillas" in position.model_fields_set:
                    custom = [chair.model_dump() for chair in position.sillas] if position.sillas is not None else None
                chairs = custom if custom is not None else default_chairs(table.capacidad)
                if not valid_chairs(table.capacidad, chairs):
                    _invalid("Las sillas deben coincidir con las plazas, tener identificadores únicos y quedar fuera de la mesa.")
                left, top, right, bottom = geometry_bounds(table.capacidad, rotation, chairs)
                if (position.x + left < -1e-7 or position.y + top < -1e-7
                        or position.x + right > payload.ancho + 1e-7 or position.y + bottom > payload.alto + 1e-7):
                    _invalid("Las mesas y sus sillas deben quedar dentro del lienzo.")
                table.plano_x, table.plano_y = position.x, position.y
                table.plano_rotacion, table.plano_sillas = rotation, custom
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
            location.plano_fondo_ancho, location.plano_fondo_alto = background_width, background_height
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
