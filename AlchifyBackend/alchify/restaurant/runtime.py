"""Carga coherente de la configuración de un restaurante desde BD y Storage."""

from __future__ import annotations

import hashlib
import io
import re
import string
import threading
import time as clock
from contextlib import nullcontext
from dataclasses import dataclass, replace
from datetime import date, datetime, time
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from pypdf import PdfReader
from sqlalchemy import select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import (
    Mesa,
    Restaurant,
    RestaurantResource,
    RestaurantScheduleException,
    RestaurantSchedulePeriod,
    Ubicacion,
)


PROMPT_FIELDS = frozenset({
    "restaurant_name", "assistant_name", "current_datetime", "weekday",
    "locations", "schedule_context", "documents_context", "specific_instructions",
})
GREETING_PERIODS = ("buenos_dias", "buenas_tardes", "buenas_noches")


class RestaurantRuntimeError(RuntimeError):
    pass


@dataclass(frozen=True)
class SchedulePeriod:
    weekday: int
    period_type: str
    start_time: time
    end_time: time


@dataclass(frozen=True)
class ScheduleException:
    service_date: date
    period_type: str
    closed: bool
    start_time: time | None
    end_time: time | None


@dataclass(frozen=True)
class RestaurantRuntimeConfig:
    restaurant_id: str
    name: str
    assistant_name: str
    timezone: str
    language: str
    reservation_duration_minutes: int
    max_party_size: int
    contact_email: str
    initial_greeting: str
    reservation_farewell: str
    phone_reservation_farewell: str
    sms_reservation_template: str
    sms_cancellation_message: str
    whatsapp_reservation_template: str
    locations: tuple[dict, ...]
    tables: tuple[dict, ...]
    schedule_periods: tuple[SchedulePeriod, ...]
    schedule_exceptions: tuple[ScheduleException, ...]
    system_prompt_template: str
    specific_instructions: str
    documents_context: str
    greeting_wavs: dict[str, bytes]
    assistant_voice: str | None = None
    assistant_dynamic_greeting: bool | None = None
    assistant_transfer_phone: str | None = None
    assistant_transfer_enabled: bool | None = None


_runtime: RestaurantRuntimeConfig | None = None
_lock = threading.Lock()
_last_scalar_refresh = 0.0
_SCALAR_REFRESH_SECONDS = 30


def _download_from_gcs(bucket_name: str, object_path: str) -> bytes:
    try:
        from google.cloud import storage
    except ImportError as error:
        raise RestaurantRuntimeError("google-cloud-storage no está instalado") from error
    return storage.Client().bucket(bucket_name).blob(object_path).download_as_bytes()


def _resource_reader() -> Callable[[str], bytes]:
    local_dir = Config.RESTAURANT_ASSETS_DIR
    if local_dir:
        root = Path(local_dir).resolve()

        def read_local(object_path: str) -> bytes:
            target = (root / object_path).resolve()
            if root not in target.parents:
                raise RestaurantRuntimeError(f"Ruta de recurso no válida: {object_path}")
            return target.read_bytes()
        return read_local
    if not Config.RESTAURANT_ASSETS_BUCKET:
        raise RestaurantRuntimeError("RESTAURANT_ASSETS_BUCKET no está configurado")
    return lambda object_path: _download_from_gcs(Config.RESTAURANT_ASSETS_BUCKET, object_path)


def _text_from_resource(raw: bytes, object_path: str, content_type: str | None) -> str:
    kind = (content_type or "").lower()
    if object_path.lower().endswith(".pdf") or kind == "application/pdf":
        try:
            return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(raw)).pages).strip()
        except Exception as error:
            raise RestaurantRuntimeError(f"PDF ilegible: {object_path}") from error
    try:
        return raw.decode("utf-8").strip()
    except UnicodeDecodeError as error:
        raise RestaurantRuntimeError(f"Recurso de texto no UTF-8: {object_path}") from error


def _validate_prompt(template: str) -> None:
    if not template:
        raise RestaurantRuntimeError("El prompt principal está vacío")
    fields = {
        field_name
        for _, field_name, _, _ in string.Formatter().parse(template)
        if field_name
    }
    unknown = fields - PROMPT_FIELDS
    if unknown:
        raise RestaurantRuntimeError("Placeholders de prompt desconocidos: " + ", ".join(sorted(unknown)))


def _validate_wav(raw: bytes) -> None:
    import wave
    try:
        with wave.open(io.BytesIO(raw), "rb") as wav:
            if wav.getnchannels() not in (1, 2) or wav.getsampwidth() not in (1, 2, 3, 4):
                raise RestaurantRuntimeError("Formato WAV de saludo no compatible")
            if wav.getnframes() <= 0:
                raise RestaurantRuntimeError("El WAV de saludo está vacío")
    except RestaurantRuntimeError:
        raise
    except Exception as error:
        raise RestaurantRuntimeError("El saludo no es un WAV válido") from error


def _greeting_period(now: datetime | None = None, timezone: str = "Europe/Madrid") -> str:
    """Devuelve la carpeta de saludo correspondiente a la hora local real."""
    local_now = now.astimezone(ZoneInfo(timezone)) if now else datetime.now(ZoneInfo(timezone))
    if 6 <= local_now.hour < 13:
        return GREETING_PERIODS[0]
    if 13 <= local_now.hour < 21:
        return GREETING_PERIODS[1]
    return GREETING_PERIODS[2]


def _greeting_path_for_voice(object_path: str, voice_name: str, period: str) -> str:
    """Devuelve el saludo específico de voz sin alterar recursos no estándar.

    La base de datos conserva ``audio/greeting.wav`` como recurso obligatorio
    para que instalaciones anteriores sigan siendo válidas. En el arranque se
    prefiere el archivo versionado por voz que vive junto a él.
    """
    normalized_path = object_path.replace("\\", "/")
    if not normalized_path.endswith("/greeting.wav"):
        return object_path
    voice = voice_name.strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]+", voice):
        return object_path
    return f"{normalized_path.removesuffix('greeting.wav')}{period}/greeting_{voice}.wav"


def _load_greeting_wavs(
    resources: list[RestaurantResource],
    reader: Callable[[str], bytes],
    *,
    dynamic: bool | None = None,
    voice: str | None = None,
) -> dict[str, bytes]:
    """Carga el saludo pregrabado solo cuando ese modo está habilitado."""

    effective_dynamic = Config.SALUDO_GRABACION if dynamic is None else dynamic
    if effective_dynamic:
        return {}

    greeting_resources = [resource for resource in resources if resource.resource_type == "greeting_audio"]
    if len(greeting_resources) != 1:
        raise RestaurantRuntimeError("Debe existir exactamente un saludo WAV habilitado")

    resource = greeting_resources[0]
    greeting_wavs: dict[str, bytes] = {}
    for period in GREETING_PERIODS:
        object_path = _greeting_path_for_voice(resource.object_path, voice or Config.LIVE_VOICE_NAME, period)
        try:
            raw = reader(object_path)
        except Exception as error:
            try:
                raw = reader(resource.object_path)
            except Exception:
                if resource.required:
                    raise RestaurantRuntimeError(
                        f"No se pudo cargar el recurso obligatorio {object_path}"
                    ) from error
                continue
        _validate_wav(raw)
        greeting_wavs[period] = raw

    if not greeting_wavs:
        raise RestaurantRuntimeError("No se pudo cargar ningún saludo WAV")
    return greeting_wavs


def load_restaurant_config(
    *,
    resource_reader: Callable[[str], bytes] | None = None,
    session_context=None,
) -> RestaurantRuntimeConfig:
    """Carga y valida una instantánea; no publica estado parcial si falla."""

    restaurant_id = Config.RESTAURANT_ID
    context = nullcontext(session_context) if session_context is not None else get_db_session()
    with context as session:
        session.info["restaurant_id"] = restaurant_id
        restaurant = session.execute(
            select(Restaurant).where(Restaurant.id == restaurant_id)
        ).scalar_one_or_none()
        if restaurant is None:
            raise RestaurantRuntimeError(f"Restaurante no encontrado: {restaurant_id}")
        if not restaurant.active:
            raise RestaurantRuntimeError(f"Restaurante inactivo: {restaurant_id}")
        locations = session.execute(
            select(Ubicacion).where(Ubicacion.restaurant_id == restaurant_id).order_by(Ubicacion.id)
        ).scalars().all()
        tables = session.execute(
            select(Mesa).where(Mesa.restaurant_id == restaurant_id).order_by(Mesa.id)
        ).scalars().all()
        periods = session.execute(
            select(RestaurantSchedulePeriod)
            .where(RestaurantSchedulePeriod.restaurant_id == restaurant_id)
            .order_by(RestaurantSchedulePeriod.weekday, RestaurantSchedulePeriod.period_type, RestaurantSchedulePeriod.start_time)
        ).scalars().all()
        exceptions = session.execute(
            select(RestaurantScheduleException)
            .where(RestaurantScheduleException.restaurant_id == restaurant_id)
            .order_by(RestaurantScheduleException.service_date, RestaurantScheduleException.period_type, RestaurantScheduleException.start_time)
        ).scalars().all()
        resources = session.execute(
            select(RestaurantResource)
            .where(RestaurantResource.restaurant_id == restaurant_id, RestaurantResource.enabled.is_(True))
            .order_by(RestaurantResource.sort_order, RestaurantResource.id)
        ).scalars().all()

        scalar_values = {
            key: getattr(restaurant, key)
            for key in (
                "name", "assistant_name", "timezone", "language",
                "reservation_duration_minutes", "max_party_size", "contact_email",
                "initial_greeting", "reservation_farewell", "phone_reservation_farewell",
                "sms_reservation_template", "sms_cancellation_message",
                "whatsapp_reservation_template",
                "assistant_voice", "assistant_dynamic_greeting",
                "assistant_transfer_phone", "assistant_transfer_enabled",
            )
        }
        if Config.RESERVATION_DURATION_OVERRIDE_MINUTES is not None:
            scalar_values["reservation_duration_minutes"] = Config.RESERVATION_DURATION_OVERRIDE_MINUTES

    if Config.ALCHIFY_MODE != "integrated" and (not locations or not tables):
        raise RestaurantRuntimeError("El restaurante debe tener ubicaciones y mesas configuradas")
    if Config.ALCHIFY_MODE != "integrated" and not any(period.period_type == "kitchen" for period in periods):
        raise RestaurantRuntimeError("El restaurante no tiene horario de cocina")

    reader = resource_reader or _resource_reader()
    loaded: dict[str, list[tuple[RestaurantResource, bytes]]] = {}
    greeting_wavs = _load_greeting_wavs(
        resources, reader,
        dynamic=scalar_values["assistant_dynamic_greeting"],
        voice=scalar_values["assistant_voice"],
    )
    for resource in resources:
        if resource.resource_type == "greeting_audio":
            continue
        object_path = resource.object_path
        try:
            raw = reader(object_path)
        except Exception as error:
            if resource.required:
                raise RestaurantRuntimeError(f"No se pudo cargar el recurso obligatorio {object_path}") from error
            continue
        if resource.sha256 and object_path == resource.object_path and hashlib.sha256(raw).hexdigest().lower() != resource.sha256.lower():
            raise RestaurantRuntimeError(f"Checksum incorrecto: {resource.object_path}")
        loaded.setdefault(resource.resource_type, []).append((resource, raw))

    prompts = loaded.get("system_prompt", [])
    if len(prompts) != 1:
        raise RestaurantRuntimeError("Debe existir exactamente un prompt principal habilitado")
    prompt = _text_from_resource(prompts[0][1], prompts[0][0].object_path, prompts[0][0].content_type)
    _validate_prompt(prompt)
    instructions = "\n\n".join(
        _text_from_resource(raw, resource.object_path, resource.content_type)
        for resource, raw in loaded.get("restaurant_instructions", [])
    )
    documents = "\n\n".join(
        _text_from_resource(raw, resource.object_path, resource.content_type)
        for resource, raw in loaded.get("context_document", [])
    )

    return RestaurantRuntimeConfig(
        restaurant_id=restaurant_id,
        locations=tuple({"id": item.id, "nombre": item.nombre} for item in locations),
        tables=tuple({"id": item.id, "ubicacion_id": item.ubicacion_id, "capacidad": item.capacidad, "activa": item.activa} for item in tables),
        schedule_periods=tuple(SchedulePeriod(p.weekday, p.period_type, p.start_time, p.end_time) for p in periods),
        schedule_exceptions=tuple(ScheduleException(e.service_date, e.period_type, e.closed, e.start_time, e.end_time) for e in exceptions),
        system_prompt_template=prompt,
        specific_instructions=instructions,
        documents_context=documents,
        greeting_wavs=greeting_wavs,
        **scalar_values,
    )


def get_restaurant_config() -> RestaurantRuntimeConfig:
    if _runtime is None:
        raise RestaurantRuntimeError("La configuración del restaurante aún no se ha cargado")
    if Config.DATABASE_URL and clock.monotonic() - _last_scalar_refresh >= _SCALAR_REFRESH_SECONDS:
        refresh_restaurant_scalars()
    return _runtime


def refresh_restaurant_scalars(*, force: bool = False) -> None:
    """Sincroniza los datos editables en todas las instancias sin recargar recursos."""
    global _runtime, _last_scalar_refresh
    with _lock:
        if _runtime is None or (not force and clock.monotonic() - _last_scalar_refresh < _SCALAR_REFRESH_SECONDS):
            return
        with get_db_session() as session:
            row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
            values = {key: getattr(row, key) for key in (
                "name", "timezone", "contact_email", "reservation_duration_minutes", "max_party_size",
                "assistant_voice", "assistant_dynamic_greeting", "assistant_transfer_phone", "assistant_transfer_enabled",
            )}
            voice = values["assistant_voice"] or Config.LIVE_VOICE_NAME
            dynamic = values["assistant_dynamic_greeting"]
            dynamic = Config.SALUDO_GRABACION if dynamic is None else dynamic
            reload_greeting = not dynamic and (
                _runtime.assistant_voice != values["assistant_voice"]
                or _runtime.assistant_dynamic_greeting != values["assistant_dynamic_greeting"]
                or not _runtime.greeting_wavs
            )
            if reload_greeting:
                resources = session.execute(
                    select(RestaurantResource).where(
                        RestaurantResource.restaurant_id == Config.RESTAURANT_ID,
                        RestaurantResource.resource_type == "greeting_audio",
                        RestaurantResource.enabled.is_(True),
                    )
                ).scalars().all()
                values["greeting_wavs"] = _load_greeting_wavs(resources, _resource_reader(), dynamic=False, voice=voice)
            elif dynamic:
                values["greeting_wavs"] = {}
        if Config.RESERVATION_DURATION_OVERRIDE_MINUTES is not None:
            values["reservation_duration_minutes"] = Config.RESERVATION_DURATION_OVERRIDE_MINUTES
        _runtime = replace(_runtime, **values)
        Config.RESTAURANT_TIMEZONE = _runtime.timezone
        _apply_assistant_settings(_runtime)
        _last_scalar_refresh = clock.monotonic()


def _apply_assistant_settings(config: RestaurantRuntimeConfig) -> None:
    if config.assistant_voice is not None:
        Config.LIVE_VOICE_NAME = config.assistant_voice
    if config.assistant_dynamic_greeting is not None:
        Config.SALUDO_GRABACION = config.assistant_dynamic_greeting
    if config.assistant_transfer_phone is not None:
        Config.TRANSFER_PHONE_NUMBER = config.assistant_transfer_phone
    if config.assistant_transfer_enabled is not None:
        Config.CALL_TRANSFER_ENABLED = config.assistant_transfer_enabled
    Config.TRANSFER_ENABLED = Config.CALL_TRANSFER_ENABLED and bool(Config.TRANSFER_PHONE_NUMBER)


def configure_restaurant(config: RestaurantRuntimeConfig) -> None:
    global _runtime, _last_scalar_refresh
    with _lock:
        _runtime = config
        _last_scalar_refresh = clock.monotonic()
        # Compatibilidad temporal para consumidores técnicos que aún leen la
        # zona desde Config; la fuente autoritativa sigue siendo la BD.
        Config.RESTAURANT_TIMEZONE = config.timezone
        _apply_assistant_settings(config)


def initialize_restaurant_config() -> RestaurantRuntimeConfig:
    config = load_restaurant_config()
    configure_restaurant(config)
    return config


def reset_restaurant_config() -> None:
    global _runtime, _last_scalar_refresh
    with _lock:
        _runtime = None
        _last_scalar_refresh = 0.0
