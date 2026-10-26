"""Documentos de contexto registrados para el clinica del servicio."""

from __future__ import annotations

import hashlib
import os
import re
import threading
from pathlib import Path

from sqlalchemy import select

from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import ClinicResource
from alchify_clinics.appointments.domain import AppointmentDomainError
from alchify_clinics.clinic.runtime import _resource_reader, _text_from_resource


_cache_lock = threading.Lock()
_cache_key: tuple | None = None
_cache_text = ""


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _document_rows(session, *, active_only: bool = False):
    query = select(ClinicResource).where(
        ClinicResource.clinic_id == Config.CLINIC_ID,
        ClinicResource.resource_type == "context_document",
    )
    if active_only:
        query = query.where(ClinicResource.enabled.is_(True))
    return (
        session.execute(query.order_by(ClinicResource.sort_order, ClinicResource.id))
        .scalars()
        .all()
    )


def current_documents_context() -> str:
    """Refresca el contexto al cambiar el manifiesto, también en otras instancias."""
    global _cache_key, _cache_text
    with get_db_session() as session:
        rows = _document_rows(session, active_only=True)
        key = tuple(
            (r.id, r.object_path, r.sha256, r.content_type, r.sort_order) for r in rows
        )
        if key == _cache_key:
            return _cache_text
        reader = _resource_reader()
        parts = []
        for row in rows:
            raw = reader(row.object_path)
            parts.append(_text_from_resource(raw, row.object_path, row.content_type))
    with _cache_lock:
        _cache_key = key
        _cache_text = "\n\n".join(parts)
        return _cache_text


def _row(session, document_id: int):
    row = session.execute(
        select(ClinicResource)
        .where(
            ClinicResource.id == document_id,
            ClinicResource.clinic_id == Config.CLINIC_ID,
            ClinicResource.resource_type == "context_document",
        )
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        raise AppointmentDomainError(
            "documento_no_encontrado", "El documento no existe."
        )
    return row


def _read(path: str) -> bytes:
    return _resource_reader()(path)


def _local_path(path: str) -> Path:
    root = Path(Config.CLINIC_ASSETS_DIR).resolve()
    target = (root / path).resolve()
    if root not in target.parents:
        raise AppointmentDomainError(
            "documento_invalido", "La ruta del documento no es válida."
        )
    return target


def _write(
    path: str, raw: bytes, *, expected: str | None, content_type: str = "text/plain"
) -> None:
    if Config.CLINIC_ASSETS_DIR:
        target = _local_path(path)
        if expected is None and target.exists():
            raise AppointmentDomainError(
                "documento_duplicado", "Ya existe un archivo con ese nombre."
            )
        if expected is not None and (
            not target.exists() or _digest(target.read_bytes()) != expected
        ):
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de guardar.",
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + f".{os.getpid()}.tmp")
        try:
            temporary.write_bytes(raw)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return
    from google.cloud import storage

    blob = storage.Client().bucket(Config.CLINIC_ASSETS_BUCKET).blob(path)
    if expected is None:
        generation = 0
    else:
        blob.reload()
        if _digest(blob.download_as_bytes()) != expected:
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de guardar.",
            )
        generation = blob.generation
    try:
        blob.upload_from_string(
            raw,
            content_type=f"{content_type}; charset=utf-8",
            if_generation_match=generation,
        )
    except Exception as error:
        from google.api_core.exceptions import PreconditionFailed

        if isinstance(error, PreconditionFailed):
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de guardar.",
            ) from error
        raise


def _delete(path: str, expected: str) -> None:
    if Config.CLINIC_ASSETS_DIR:
        target = _local_path(path)
        if not target.exists() or _digest(target.read_bytes()) != expected:
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de eliminar.",
            )
        target.unlink()
        return
    from google.cloud import storage

    blob = storage.Client().bucket(Config.CLINIC_ASSETS_BUCKET).blob(path)
    blob.reload()
    if _digest(blob.download_as_bytes()) != expected:
        raise AppointmentDomainError(
            "conflicto_concurrencia", "El documento cambió. Recarga antes de eliminar."
        )
    try:
        blob.delete(if_generation_match=blob.generation)
    except Exception as error:
        from google.api_core.exceptions import PreconditionFailed

        if isinstance(error, PreconditionFailed):
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de eliminar.",
            ) from error
        raise


def _summary(row):
    return {
        "id": row.id,
        "name": Path(row.object_path).stem.replace("_", " ").capitalize(),
        "object_path": row.object_path,
        "content_type": row.content_type or "text/plain",
        "enabled": row.enabled,
        "required": row.required,
        "editable": row.object_path.lower().endswith((".txt", ".md")),
    }


def list_documents():
    with get_db_session() as session:
        return [_summary(row) for row in _document_rows(session)]


def get_document(document_id: int):
    with get_db_session() as session:
        row = _row(session, document_id)
        raw = _read(row.object_path)
        return {
            **_summary(row),
            "content": _text_from_resource(raw, row.object_path, row.content_type),
            "version": _digest(raw),
        }


def create_document(filename: str, content: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}\.txt", filename):
        raise AppointmentDomainError(
            "documento_invalido", "El nombre de archivo debe ser un .txt válido."
        )
    path = f"context/{filename}"
    raw = content.encode("utf-8")
    uploaded = False
    try:
        with get_db_session() as session:
            if any(row.object_path == path for row in _document_rows(session)):
                raise AppointmentDomainError(
                    "documento_duplicado", "Ya existe un documento con ese nombre."
                )
            _write(path, raw, expected=None)
            uploaded = True
            row = ClinicResource(
                clinic_id=Config.CLINIC_ID,
                resource_type="context_document",
                object_path=path,
                content_type="text/plain",
                required=False,
                enabled=True,
                sort_order=100,
                sha256=_digest(raw),
            )
            session.add(row)
            session.flush()
            result = {**_summary(row), "content": content, "version": row.sha256}
        return result
    except Exception:
        if uploaded:
            try:
                _delete(path, _digest(raw))
            except Exception:
                pass  # La siguiente alta detectará el objeto huérfano.
        raise


def update_document(document_id: int, content: str, version: str):
    raw = content.encode("utf-8")
    overwritten = False
    previous = b""
    path = ""
    content_type = "text/plain"
    try:
        with get_db_session() as session:
            row = _row(session, document_id)
            if not row.enabled:
                raise AppointmentDomainError(
                    "documento_invalido",
                    "El documento está inactivo y no se puede editar.",
                )
            if not row.object_path.lower().endswith((".txt", ".md")):
                raise AppointmentDomainError(
                    "documento_invalido", "Este formato es de solo lectura."
                )
            path = row.object_path
            content_type = row.content_type or "text/plain"
            previous = _read(path)
            if _digest(previous) != version:
                raise AppointmentDomainError(
                    "conflicto_concurrencia",
                    "El documento cambió. Recarga antes de guardar.",
                )
            _write(path, raw, expected=version, content_type=content_type)
            overwritten = True
            row.sha256 = _digest(raw)
            result = {**_summary(row), "content": content, "version": row.sha256}
        return result
    except Exception:
        if overwritten:
            try:
                _write(path, previous, expected=_digest(raw), content_type=content_type)
            except Exception:
                pass  # No sobrescribir cambios concurrentes al compensar el error.
        raise


def delete_document(document_id: int, version: str):
    with get_db_session() as session:
        row = _row(session, document_id)
        current = _read(row.object_path)
        if _digest(current) != version:
            raise AppointmentDomainError(
                "conflicto_concurrencia",
                "El documento cambió. Recarga antes de eliminar.",
            )
        row.enabled = False
        path = row.object_path
    # La baja se confirma antes de borrar el objeto para que ningún prompt nuevo
    # intente cargar un archivo que ya no existe.
    _delete(path, version)
    with get_db_session() as session:
        row = _row(session, document_id)
        session.delete(row)
