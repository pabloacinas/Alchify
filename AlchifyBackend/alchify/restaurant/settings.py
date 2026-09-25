"""Lectura y edición de los datos generales del restaurante del servicio."""

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant, RestaurantResource
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant.runtime import (
    GREETING_PERIODS, RestaurantRuntimeError, _greeting_path_for_voice,
    _load_greeting_wavs, _resource_reader,
    get_restaurant_config, refresh_restaurant_scalars,
)


FIELDS = ("name", "timezone", "contact_email", "reservation_duration_minutes", "max_party_size")
VOICES = frozenset({
    "Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede",
    "Callirrhoe", "Autonoe", "Enceladus", "Iapetus", "Umbriel", "Algieba",
    "Despina", "Erinome", "Algenib", "Rasalgethi", "Laomedeia", "Achernar",
    "Alnilam", "Schedar", "Gacrux", "Pulcherrima", "Achird",
    "Zubenelgenubi", "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat",
})


def general_settings() -> dict:
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
        values = {field: getattr(row, field) for field in FIELDS}
    if Config.RESERVATION_DURATION_OVERRIDE_MINUTES is not None:
        values["reservation_duration_minutes"] = Config.RESERVATION_DURATION_OVERRIDE_MINUTES
    return values


def update_general_settings(values: dict) -> dict:
    try:
        ZoneInfo(values["timezone"])
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ReservationDomainError("ajustes_invalidos", "La zona horaria no es válida.") from error
    if Config.RESERVATION_DURATION_OVERRIDE_MINUTES is not None and (
        values["reservation_duration_minutes"] != Config.RESERVATION_DURATION_OVERRIDE_MINUTES
    ):
        raise ReservationDomainError("ajustes_invalidos", "La duración de reserva está fijada por el servicio.")
    with get_db_session() as session:
        row = session.execute(
            select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()
        ).scalar_one()
        for field in FIELDS:
            if field == "reservation_duration_minutes" and Config.RESERVATION_DURATION_OVERRIDE_MINUTES is not None:
                continue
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


def update_assistant_settings(values: dict) -> dict:
    voice = values["voice"]
    phone = values["transfer_phone"] or ""
    if voice not in VOICES:
        raise ReservationDomainError("ajustes_invalidos", "Selecciona una voz compatible con Gemini Live.")
    if phone and not re.fullmatch(r"\+[1-9][0-9]{6,14}", phone):
        raise ReservationDomainError("ajustes_invalidos", "El teléfono debe estar en formato internacional, por ejemplo +34900111222.")
    if values["transfer_enabled"] and not phone:
        raise ReservationDomainError("ajustes_invalidos", "Indica un teléfono antes de activar la transferencia.")
    if phone and phone == Config.TWILIO_SMS_FROM_NUMBER:
        raise ReservationDomainError("ajustes_invalidos", "El teléfono de transferencia no puede ser el número de entrada del asistente.")
    dynamic = values["greeting_mode"] == "dynamic"
    get_restaurant_config()
    with get_db_session() as session:
        row = session.execute(
            select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()
        ).scalar_one()
        if not dynamic:
            resources = session.execute(select(RestaurantResource).where(
                RestaurantResource.restaurant_id == Config.RESTAURANT_ID,
                RestaurantResource.resource_type == "greeting_audio",
                RestaurantResource.enabled.is_(True),
            )).scalars().all()
            reader = _resource_reader()
            try:
                _load_greeting_wavs(resources, reader, dynamic=False, voice=voice)
            except (RestaurantRuntimeError, FileNotFoundError) as error:
                raise ReservationDomainError(
                    "ajustes_invalidos", "No hay un saludo WAV disponible para activar el modo grabado."
                ) from error
            current_voice = row.assistant_voice or Config.LIVE_VOICE_NAME
            if voice != current_voice:
                resource = resources[0]
                try:
                    for period in GREETING_PERIODS:
                        path = _greeting_path_for_voice(resource.object_path, voice, period)
                        if path == resource.object_path:
                            raise FileNotFoundError(path)
                        reader(path)
                except Exception as error:
                    raise ReservationDomainError(
                        "ajustes_invalidos",
                        "Para cambiar de voz con saludo grabado, sube antes los WAV de esa voz o selecciona saludo generado.",
                    ) from error
        row.assistant_voice = voice
        row.assistant_dynamic_greeting = dynamic
        row.assistant_transfer_phone = phone
        row.assistant_transfer_enabled = values["transfer_enabled"]
    refresh_restaurant_scalars(force=True)
    return assistant_settings()
