"""Configuración central del backend.

En Cloud Run todos los valores llegan mediante variables de entorno o Secret
Manager. ``private_secrets.py`` se conserva únicamente como compatibilidad para
el desarrollo local y nunca se incluye en las imágenes Docker.
"""

import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote, urlencode


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GEMINI_TEXT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_LIVE_MODEL = "gemini-live-2.5-flash-native-audio"
DEFAULT_GEMINI_TEXT_LOCATION = "eu"

try:
    from dotenv import load_dotenv

    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass

try:
    import private_secrets as _private_secrets
except ImportError:
    _private_secrets = None


def _setting(name: str, default: str = "") -> str:
    """Lee primero el entorno y usa el archivo local solo como compatibilidad."""
    value = os.getenv(name)
    if value is not None and value.strip():
        return value.strip()
    if _private_secrets is not None:
        return str(getattr(_private_secrets, name, default)).strip()
    return default


def _integer(name: str, default: int) -> int:
    try:
        return int(_setting(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} debe ser un entero válido.") from error


def _assistant_max_party_size() -> int:
    """Límite comercial exclusivo de asistentes, conservando el 0 como opt-out.

    ``_setting`` trata una cadena vacía como ausente, pero aquí una variable
    declarada vacía tiene significado operativo: desactivar esta política.
    """
    raw = os.getenv("ASSISTANT_MAX_PARTY_SIZE")
    if raw is None:
        return 20
    raw = raw.strip()
    if not raw or raw == "0":
        return 0
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError("ASSISTANT_MAX_PARTY_SIZE debe ser un entero válido.") from error
    if value < 0:
        raise ValueError("ASSISTANT_MAX_PARTY_SIZE no puede ser negativo.")
    return value


def _boolean(name: str, default: bool) -> bool:
    raw = _setting(name, "true" if default else "false").lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} debe ser true o false.")


def _reservation_duration_override_minutes() -> int | None:
    """Lee la duración operativa, manteniendo la variable histórica en horas.

    La configuración multirrestaurante guarda una duración base en PostgreSQL,
    pero los servicios ya desplegados siguen declarando
    ``RESERVATION_DURATION_HOURS``. Cuando existe una variable de entorno, debe
    prevalecer sobre esa base para que cambiar la revisión del servicio tenga
    efecto real.
    """
    raw_minutes = _setting("RESERVATION_DURATION_MINUTES")
    raw_hours = _setting("RESERVATION_DURATION_HOURS")
    if not raw_minutes and not raw_hours:
        return None
    try:
        minutes = Decimal(raw_minutes) if raw_minutes else Decimal(raw_hours) * 60
    except InvalidOperation as error:
        name = "RESERVATION_DURATION_MINUTES" if raw_minutes else "RESERVATION_DURATION_HOURS"
        raise ValueError(f"{name} debe ser un número válido.") from error
    if minutes <= 0 or minutes != minutes.to_integral_value():
        raise ValueError("La duración de reserva debe equivaler a un número entero positivo de minutos.")
    return int(minutes)


def _database_url() -> str | None:
    """Construye una URL PostgreSQL local o por socket de Cloud SQL."""
    explicit_url = _setting("DATABASE_URL")
    if explicit_url:
        return explicit_url

    user = _setting("DB_USER")
    password = _setting("DB_PASSWORD")
    database = _setting("DB_NAME")
    connection_name = _setting("INSTANCE_CONNECTION_NAME")
    if not all((user, password, database, connection_name)):
        return None

    credentials = f"{quote(user, safe='')}:{quote(password, safe='')}"
    query = urlencode({"host": f"/cloudsql/{connection_name}"})
    return f"postgresql+psycopg://{credentials}@/{quote(database, safe='')}?{query}"


class Config:
    """Parámetros del sistema, tipados y configurables por entorno."""

    APP_ENV = _setting("APP_ENV", "development").lower()
    ALCHIFY_MODE = _setting("ALCHIFY_MODE", "complete").lower()
    INTEGRATED_PROVIDER = _setting("INTEGRATED_PROVIDER").lower()
    COVERMANAGER_TRANSPORT = _setting("COVERMANAGER_TRANSPORT").lower()
    COVERMANAGER_RESTAURANT_SLUG = _setting("COVERMANAGER_RESTAURANT_SLUG")
    COVERMANAGER_API_KEY = _setting("COVERMANAGER_API_KEY")
    RESTAURANT_ID = _setting(
        "RESTAURANT_ID",
        "alchi-burger" if APP_ENV != "production" else "",
    ).lower()
    RESTAURANT_ASSETS_BUCKET = _setting("RESTAURANT_ASSETS_BUCKET")
    RESTAURANT_ASSETS_DIR = _setting("RESTAURANT_ASSETS_DIR")

    # Google Cloud / Gemini. Texto y Live tienen regiones disponibles distintas.
    GCP_PROJECT_ID = _setting("GCP_PROJECT_ID")
    GCP_LOCATION = _setting("GCP_LOCATION", "europe-southwest1")
    GEMINI_TEXT_LOCATION = _setting("GEMINI_TEXT_LOCATION", DEFAULT_GEMINI_TEXT_LOCATION)
    GEMINI_LIVE_LOCATION = _setting("GEMINI_LIVE_LOCATION", GCP_LOCATION)
    # El agente conversacional de WhatsApp usa la ubicación multirregional
    # europea. No debe heredar la región de Live: son APIs y disponibilidad
    # de modelos independientes.
    GEMINI_WHATSAPP_LOCATION = _setting("GEMINI_WHATSAPP_LOCATION", "eu")
    GEMINI_TEXT_MODEL = _setting("GEMINI_TEXT_MODEL", DEFAULT_GEMINI_TEXT_MODEL)
    GEMINI_WHATSAPP_MODEL = _setting("GEMINI_WHATSAPP_MODEL", "gemini-3.5-flash")
    GEMINI_LIVE_MODEL = _setting(
        "GEMINI_LIVE_MODEL",
        DEFAULT_GEMINI_LIVE_MODEL,
    )
    # Vertex AI sigue siendo el camino operativo predeterminado. Gemini API
    # permite probar modelos Live publicados antes o fuera de Vertex.
    GEMINI_LIVE_PROVIDER = _setting("GEMINI_LIVE_PROVIDER", "vertex").lower()
    GEMINI_API_KEY = _setting("GEMINI_API_KEY")
    # Personalidad opcional para demostraciones del asistente de voz.
    ALCHI_ASTURIAN_MODE = _boolean("ALCHI_ASTURIAN_MODE", False)
    GEMINI_MODEL = GEMINI_TEXT_MODEL

    TEMPERATURE = float(_setting("GEMINI_TEMPERATURE", "0.7"))
    MAX_TOKENS = _integer("GEMINI_MAX_TOKENS", 800)
    MAX_MENSAJES_HISTORIAL = _integer("MAX_MENSAJES_HISTORIAL", 20)

    # PostgreSQL.
    DATABASE_URL = _database_url()
    # Compatibilidad para código ejecutado antes de cargar la configuración
    # del restaurante. En runtime la zona autoritativa procede de PostgreSQL.
    RESTAURANT_TIMEZONE = _setting("RESTAURANT_TIMEZONE", "Europe/Madrid")
    # Si no se declara, la duración autoritativa sigue siendo la configurada
    # para el restaurante en PostgreSQL.
    RESERVATION_DURATION_OVERRIDE_MINUTES = _reservation_duration_override_minutes()
    EXPECTED_SCHEMA_REVISION = "e4a7b8c9d0e1"
    DB_POOL_SIZE = _integer("DB_POOL_SIZE", 5)
    DB_MAX_OVERFLOW = _integer("DB_MAX_OVERFLOW", 2)
    DB_POOL_TIMEOUT = _integer("DB_POOL_TIMEOUT", 10)
    DB_POOL_RECYCLE = _integer("DB_POOL_RECYCLE", 1800)
    PORT = _integer("PORT", 8080)

    # Aplicación y autenticación.
    APP_JWT_SECRET = _setting("APP_JWT_SECRET", "alchify-local-jwt-secret-change-me")
    APP_JWT_ALGORITHM = "HS256"
    AUTH_ACCESS_MINUTES = _integer("AUTH_ACCESS_MINUTES", 15)
    AUTH_REFRESH_HOURS = _integer("AUTH_REFRESH_HOURS", 12)
    AUTH_COOKIE_SECURE = _boolean("AUTH_COOKIE_SECURE", False)
    CORS_ALLOWED_ORIGINS = tuple(
        origin.strip()
        for origin in _setting(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:8081,http://localhost:19006,http://localhost:3000,https://app.alchify.co",
        ).split(",")
        if origin.strip()
    )
    INTERNAL_DISPATCH_SECRET = _setting(
        "INTERNAL_DISPATCH_SECRET",
        "alchify-local-dispatch-secret",
    )

    RESTAURANT_CONTACT_EMAIL = _setting("RESTAURANT_CONTACT_EMAIL", "admin@alchify.co")
    VAPID_PUBLIC_KEY = _setting("VAPID_PUBLIC_KEY")
    VAPID_PRIVATE_KEY = _setting("VAPID_PRIVATE_KEY")
    VAPID_SUBJECT = _setting("VAPID_SUBJECT", f"mailto:{RESTAURANT_CONTACT_EMAIL}")
    EXPO_ACCESS_TOKEN = _setting("EXPO_ACCESS_TOKEN")

    # Voz global.
    LIVE_LANGUAGE = _setting("GEMINI_LIVE_LANGUAGE", "es-ES")
    LIVE_VOICE_NAME = _setting("GEMINI_LIVE_VOICE", "Umbriel")
    LIVE_INPUT_SAMPLE_RATE = 16000
    LIVE_OUTPUT_SAMPLE_RATE = 24000
    LIVE_INPUT_CHUNK_MS = 20
    # Fin de turno rápido para telefonía; sigue siendo configurable por si una
    # instalación necesita tolerar pausas más largas.
    LIVE_SILENCE_DURATION_MS = _integer("LIVE_SILENCE_DURATION_MS", 1000)
    # Tras abrir el micrófono después de una locución, reintenta si el cliente
    # no ha empezado a hablar en este tiempo.
    LIVE_RESPONSE_TIMEOUT_SECONDS = _integer("LIVE_RESPONSE_TIMEOUT_SECONDS", 7)
    # Si Gemini detecta actividad de voz pero no consigue producir ninguna
    # transcripción comprensible, se considera ruido o música de fondo.
    LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS = _integer(
        "LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS", 12
    )
    # Límite absoluto de una intervención. Evita que una señal continua deje
    # la llamada bloqueada indefinidamente; Gemini decide qué responder con lo
    # que haya entendido hasta ese momento.
    LIVE_MAX_UTTERANCE_SECONDS = _integer("LIVE_MAX_UTTERANCE_SECONDS", 25)
    # Tras completar una gestión de reserva, permite continuar la conversación
    # en vez de cerrar automáticamente la llamada.
    COLGAR_LLAMADA = _boolean("COLGAR_LLAMADA", False)
    # El flujo histórico sigue siendo el valor seguro por defecto. Activarlo
    # prepara Gemini Live mientras Twilio aún está haciendo ringing.
    SALUDO_GRABACION = _boolean("SALUDO_GRABACION", False)
    LIVE_PREWARM_TIMEOUT_SECONDS = float(_setting("LIVE_PREWARM_TIMEOUT_SECONDS", "1.25"))
    LIVE_PREWARM_TTL_SECONDS = _integer("LIVE_PREWARM_TTL_SECONDS", 30)
    AUDIO_OUTPUT_DEVICE = _setting("AUDIO_OUTPUT_DEVICE")

    # Twilio SMS / WhatsApp.
    MESSAGE_MODEL = _setting("MESSAGE_CHANNEL", _setting("MESSAGE_MODEL", "none")).lower()
    TWILIO_ACCOUNT_SID = _setting("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = _setting("TWILIO_AUTH_TOKEN")
    # Programmable Voice puede vivir en una Processing Region distinta de
    # US1. Las credenciales regionales se mantienen separadas para no alterar
    # SMS/WhatsApp ni la validación de webhooks.
    TWILIO_VOICE_ACCOUNT_SID = _setting("TWILIO_VOICE_ACCOUNT_SID", TWILIO_ACCOUNT_SID)
    TWILIO_VOICE_REGION = _setting("TWILIO_VOICE_REGION", "us1").lower()
    TWILIO_VOICE_EDGE = _setting("TWILIO_VOICE_EDGE").lower()
    TWILIO_VOICE_API_KEY_SID = _setting("TWILIO_VOICE_API_KEY_SID")
    TWILIO_VOICE_API_KEY_SECRET = _setting("TWILIO_VOICE_API_KEY_SECRET")
    TWILIO_SMS_FROM_NUMBER = _setting("TWILIO_SMS_FROM_NUMBER")
    TWILIO_WHATSAPP_FROM_NUMBER = _setting("TWILIO_WHATSAPP_FROM_NUMBER")
    TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE = _setting(
        "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE"
    )
    TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT = _setting(
        "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT"
    )
    TWILIO_WHATSAPP_CONTENT_SID_CANCELACION = _setting(
        "TWILIO_WHATSAPP_CONTENT_SID_CANCELACION"
    )
    SMS_ENABLED = _boolean("SMS_ENABLED", True)
    SMS_DEFAULT_COUNTRY_CODE = _setting("SMS_DEFAULT_COUNTRY_CODE", "+34")
    WHATSAPP_ENABLED = _boolean("WHATSAPP_ENABLED", True)
    WHATSAPP_CHATBOT_ENABLED = _boolean("WHATSAPP_CHATBOT_ENABLED", False)
    WHATSAPP_RATE_LIMIT = _integer("WHATSAPP_RATE_LIMIT", 50)
    WHATSAPP_RATE_WINDOW_MINUTES = _integer("WHATSAPP_RATE_WINDOW_MINUTES", 60)
    WHATSAPP_DEFAULT_COUNTRY_CODE = _setting("WHATSAPP_DEFAULT_COUNTRY_CODE", "+34")
    # Política comercial de los asistentes de voz y WhatsApp. No sustituye
    # ``restaurantes.max_party_size``, que sigue rigiendo panel y API.
    ASSISTANT_MAX_PARTY_SIZE = _assistant_max_party_size()
    DEBUG_RESERVAS = _boolean("DEBUG_RESERVAS", APP_ENV != "production")
    LOG_CALL_CONTENT = _boolean("LOG_CALL_CONTENT", APP_ENV != "production")
    # Flujo seguro de propuestas/confirmaciones para Gemini Live. Se activa
    # por revisión para permitir un despliegue gradual por restaurante.

    # Telefonía y transferencia.
    TRANSFER_PHONE_NUMBER = _setting("TWILIO_TRANSFER_PHONE_NUMBER")
    TRANSFER_CALLER_ID = _setting("TRANSFER_CALLER_ID") or TWILIO_SMS_FROM_NUMBER
    TRANSFER_TIMEOUT_SECONDS = _integer("TRANSFER_TIMEOUT_SECONDS", 25)
    # Valor inicial. Una edición autenticada de Ajustes → Asistente puede
    # sustituirlo; nunca basta con que exista un número de destino.
    CALL_TRANSFER_ENABLED = _boolean("CALL_TRANSFER_ENABLED", False)
    TRANSFER_ENABLED = CALL_TRANSFER_ENABLED and bool(TRANSFER_PHONE_NUMBER)
    TWILIO_VALIDATE_SIGNATURES = _boolean("TWILIO_VALIDATE_SIGNATURES", APP_ENV == "production")
    TELEFONIA_SAMPLE_RATE = 8000
    TELEFONIA_FRAME_BYTES = 160
    TELEFONIA_PUBLIC_HOST = _setting("TELEFONIA_PUBLIC_HOST")
    TELEFONIA_PORT = _integer("TELEFONIA_PORT", 5050)

    @classmethod
    def validate_live_provider(cls) -> None:
        """Valida el proveedor Live antes de crear una conexión WebSocket."""
        if cls.GEMINI_LIVE_PROVIDER not in {"vertex", "gemini_api"}:
            raise RuntimeError(
                "GEMINI_LIVE_PROVIDER debe ser 'vertex' o 'gemini_api'."
            )
        if cls.GEMINI_LIVE_PROVIDER == "gemini_api" and not cls.GEMINI_API_KEY:
            raise RuntimeError(
                "GEMINI_API_KEY es obligatoria cuando GEMINI_LIVE_PROVIDER=gemini_api."
            )

    @classmethod
    def validate_runtime(cls) -> None:
        """Impide publicar una revisión productiva con valores locales o incompletos."""
        if cls.ALCHIFY_MODE not in {"basic", "complete", "integrated"}:
            raise RuntimeError("ALCHIFY_MODE debe ser 'basic', 'complete' o 'integrated'.")
        if cls.ALCHIFY_MODE == "integrated":
            if cls.INTEGRATED_PROVIDER != "covermanager":
                raise RuntimeError("INTEGRATED_PROVIDER=covermanager es obligatorio en modo integrated.")
            if cls.COVERMANAGER_TRANSPORT not in {"mock", "http"}:
                raise RuntimeError("COVERMANAGER_TRANSPORT debe ser 'mock' o 'http'.")
            if not cls.COVERMANAGER_RESTAURANT_SLUG:
                raise RuntimeError("COVERMANAGER_RESTAURANT_SLUG es obligatorio en modo integrated.")
            if cls.COVERMANAGER_TRANSPORT == "http" and not cls.COVERMANAGER_API_KEY:
                raise RuntimeError("COVERMANAGER_API_KEY es obligatoria para el transporte HTTP.")
            if cls.APP_ENV == "production" and cls.COVERMANAGER_TRANSPORT == "mock":
                raise RuntimeError("COVERMANAGER_TRANSPORT=mock no está permitido en producción.")
        cls.validate_live_provider()
        if cls.APP_ENV != "production":
            return

        required = {
            "DATABASE_URL o DB_*/INSTANCE_CONNECTION_NAME": cls.DATABASE_URL,
            "GCP_PROJECT_ID": cls.GCP_PROJECT_ID,
            "APP_JWT_SECRET": cls.APP_JWT_SECRET,
            "INTERNAL_DISPATCH_SECRET": cls.INTERNAL_DISPATCH_SECRET,
            "RESTAURANT_ID": cls.RESTAURANT_ID,
            "RESTAURANT_ASSETS_BUCKET": cls.RESTAURANT_ASSETS_BUCKET,
            "TWILIO_ACCOUNT_SID": cls.TWILIO_ACCOUNT_SID,
            "TWILIO_AUTH_TOKEN": cls.TWILIO_AUTH_TOKEN,
        }
        if cls.TWILIO_VOICE_REGION not in {"", "us1"}:
            required["TWILIO_VOICE_ACCOUNT_SID"] = cls.TWILIO_VOICE_ACCOUNT_SID
            required["TWILIO_VOICE_EDGE"] = cls.TWILIO_VOICE_EDGE
            required["TWILIO_VOICE_API_KEY_SID"] = cls.TWILIO_VOICE_API_KEY_SID
            required["TWILIO_VOICE_API_KEY_SECRET"] = cls.TWILIO_VOICE_API_KEY_SECRET
        if cls.MESSAGE_MODEL == "sms":
            required["TWILIO_SMS_FROM_NUMBER"] = cls.TWILIO_SMS_FROM_NUMBER
            required["TELEFONIA_PUBLIC_HOST"] = cls.TELEFONIA_PUBLIC_HOST
        elif cls.MESSAGE_MODEL == "whatsapp":
            required["TWILIO_WHATSAPP_FROM_NUMBER"] = cls.TWILIO_WHATSAPP_FROM_NUMBER
            required["TELEFONIA_PUBLIC_HOST"] = cls.TELEFONIA_PUBLIC_HOST
        elif cls.MESSAGE_MODEL not in {"none", "off", "disabled", ""}:
            raise RuntimeError("MESSAGE_CHANNEL debe ser 'sms', 'whatsapp' o 'none'.")

        if cls.WHATSAPP_CHATBOT_ENABLED:
            required["TWILIO_WHATSAPP_FROM_NUMBER"] = cls.TWILIO_WHATSAPP_FROM_NUMBER
            required["TELEFONIA_PUBLIC_HOST"] = cls.TELEFONIA_PUBLIC_HOST
            if not cls.WHATSAPP_ENABLED:
                raise RuntimeError("WHATSAPP_CHATBOT_ENABLED requiere WHATSAPP_ENABLED=true.")

        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cls.RESTAURANT_ID or ""):
            raise RuntimeError("RESTAURANT_ID debe ser un slug en minúsculas.")

        missing = [name for name, value in required.items() if not value]
        insecure = []
        if cls.APP_JWT_SECRET == "alchify-local-jwt-secret-change-me":
            insecure.append("APP_JWT_SECRET")
        if cls.INTERNAL_DISPATCH_SECRET == "alchify-local-dispatch-secret":
            insecure.append("INTERNAL_DISPATCH_SECRET")
        if not cls.AUTH_COOKIE_SECURE:
            insecure.append("AUTH_COOKIE_SECURE=true")
        if missing or insecure:
            details = []
            if missing:
                details.append("faltan: " + ", ".join(missing))
            if insecure:
                details.append("configuración insegura: " + ", ".join(insecure))
            raise RuntimeError("Configuración de producción inválida (" + "; ".join(details) + ").")
