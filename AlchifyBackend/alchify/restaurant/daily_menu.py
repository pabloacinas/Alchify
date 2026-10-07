"""Menú canónico Markdown, con respaldo del TXT y concurrencia por tenant."""
from __future__ import annotations

import logging

from sqlalchemy import select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant, RestaurantResource
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import documents

logger = logging.getLogger(__name__)
MENU_PATH = "context/menu_del_dia.md"
LEGACY_PATH = "context/menu_del_dia.txt"


def _rows(session, *, lock=False):
    query = select(RestaurantResource).where(
        RestaurantResource.restaurant_id == Config.RESTAURANT_ID,
        RestaurantResource.resource_type == "context_document",
        RestaurantResource.object_path.in_((MENU_PATH, LEGACY_PATH)),
    ).order_by(RestaurantResource.id)
    return session.execute(query.with_for_update() if lock else query).scalars().all()


def _active(rows):
    return next((row for path in (MENU_PATH, LEGACY_PATH)
                 for row in rows if row.enabled and row.object_path == path), None)


def _detail(row, raw):
    return {**documents._summary(row), "content": raw.decode("utf-8"), "version": documents._digest(raw)}


def get_daily_menu():
    with get_db_session() as session:
        row = _active(_rows(session))
        return _detail(row, documents._read(row.object_path)) if row else None


def save_daily_menu(content: str, version: str | None):
    if not content.strip() or len(content) > 100_000:
        raise ReservationDomainError("documento_invalido", "Escribe un menú de hasta 100.000 caracteres.")
    raw = content.encode("utf-8")
    previous = None
    previous_type = "text/markdown"
    written = False
    try:
        with get_db_session() as session:
            # También serializa altas cuando todavía no hay una fila de recurso.
            session.execute(select(Restaurant).where(
                Restaurant.id == Config.RESTAURANT_ID,
            ).with_for_update()).scalar_one()
            rows = _rows(session, lock=True)
            current = _active(rows)
            current_version = documents._digest(documents._read(current.object_path)) if current else None
            if current_version != version:
                raise ReservationDomainError("conflicto_concurrencia", "El menú cambió. Recarga antes de guardar.")
            target = next((row for row in rows if row.object_path == MENU_PATH), None)
            if target:
                previous = documents._read(MENU_PATH)
                previous_type = target.content_type or "text/plain"
            documents._write(MENU_PATH, raw, expected=documents._digest(previous) if previous is not None else None,
                             content_type="text/markdown")
            written = True
            if target is None:
                target = RestaurantResource(
                    restaurant_id=Config.RESTAURANT_ID, resource_type="context_document",
                    object_path=MENU_PATH, required=current.required if current else False,
                    sort_order=current.sort_order if current else 100,
                )
                session.add(target)
            target.enabled = True
            target.content_type = "text/markdown"
            target.sha256 = documents._digest(raw)
            for row in rows:
                if row.object_path == LEGACY_PATH:
                    row.enabled = False  # Se conservan la fila y el archivo como respaldo.
            session.flush()
            result = _detail(target, raw)
        return result
    except Exception:
        if written:
            try:
                if previous is None:
                    documents._delete(MENU_PATH, documents._digest(raw))
                else:
                    documents._write(MENU_PATH, previous, expected=documents._digest(raw), content_type=previous_type)
            except Exception:
                logger.error("daily_menu_compensation_failed restaurant_id=%s", Config.RESTAURANT_ID)
        raise
