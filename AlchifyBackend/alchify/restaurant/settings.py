"""Lectura y edición de los datos generales del restaurante del servicio."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant, Mesa
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant.runtime import (
    get_restaurant_config, refresh_restaurant_scalars,
)


FIELDS = ("name", "timezone", "contact_email", "reservation_duration_minutes", "max_party_size")


def table_settings() -> dict:
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
        return {"numeracion_por_zona": row.numeracion_por_zona}


def update_table_settings(by_zone: bool, *, username: str) -> dict:
    try:
        with get_db_session() as session:
            row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()).scalar_one()
            before = bool(row.numeracion_por_zona)
            if not by_zone:
                duplicates = session.execute(select(Mesa.id, func.count(Mesa.pk)).where(
                    Mesa.restaurant_id == Config.RESTAURANT_ID,
                ).group_by(Mesa.id).having(func.count(Mesa.pk) > 1)).all()
                if duplicates:
                    numbers = [number for number, _ in duplicates]
                    raise ReservationDomainError("numeracion_global_conflicto", "Renumera las mesas repetidas antes de activar la numeración global.", {"numeros": numbers})
            row.numeracion_por_zona = by_zone
            session.flush()
            if before != by_zone:
                import json
                session.execute(text("""INSERT INTO admin_audit_log
                    (username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot)
                    VALUES (:username, 'table_numbering.updated', 'restaurant', :restaurant, :restaurant, CAST(:before AS jsonb), CAST(:after AS jsonb))"""), {
                    "username": username, "restaurant": Config.RESTAURANT_ID,
                    "before": json.dumps({"numeracion_por_zona": before}),
                    "after": json.dumps({"numeracion_por_zona": by_zone}),
                })
    except IntegrityError as error:
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == "uq_mesas_restaurant_global_numero":
            raise ReservationDomainError("numeracion_global_conflicto", "Renumera las mesas repetidas antes de activar la numeración global.") from error
        raise
    return {"numeracion_por_zona": by_zone}



def general_settings() -> dict:
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
        values = {field: getattr(row, field) for field in FIELDS}
    return values


def update_general_settings(values: dict) -> dict:
    try:
        ZoneInfo(values["timezone"])
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ReservationDomainError("ajustes_invalidos", "La zona horaria no es válida.") from error
    with get_db_session() as session:
        row = session.execute(
            select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()
        ).scalar_one()
        for field in FIELDS:
            setattr(row, field, values[field])
    refresh_restaurant_scalars(force=True)
    return general_settings()


def assistant_settings() -> dict:
    get_restaurant_config()  # Refresca la configuración de otras instancias si corresponde.
    return {
        "voice": Config.LIVE_VOICE_NAME,
        "greeting_mode": "dynamic" if Config.SALUDO_GRABACION else "prerecorded",
        "transfer_phone": Config.TRANSFER_PHONE_NUMBER or None,
        "transfer_enabled": Config.TRANSFER_ENABLED,
    }
