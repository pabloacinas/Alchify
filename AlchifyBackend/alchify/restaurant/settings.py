"""Lectura y edición de los datos generales del restaurante del servicio."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant.runtime import (
    get_restaurant_config, refresh_restaurant_scalars,
)


FIELDS = ("name", "timezone", "contact_email", "reservation_duration_minutes", "max_party_size")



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
