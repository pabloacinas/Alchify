import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass

try:
    import private_secrets
    _GCP_PROJECT_ID = getattr(private_secrets, "GCP_PROJECT_ID", "")
    _GCP_LOCATION = getattr(private_secrets, "GCP_LOCATION", "us-central1")
    _TWILIO_ACCOUNT_SID = getattr(private_secrets, "TWILIO_ACCOUNT_SID", "")
    _TWILIO_AUTH_TOKEN = getattr(private_secrets, "TWILIO_AUTH_TOKEN", "")
    _TWILIO_SMS_FROM_NUMBER = getattr(private_secrets, "TWILIO_SMS_FROM_NUMBER", "")
    _TWILIO_WHATSAPP_FROM_NUMBER = getattr(private_secrets, "TWILIO_WHATSAPP_FROM_NUMBER", "")
    _TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE = getattr(private_secrets, "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE", "")
    _TWILIO_TRANSFER_PHONE_NUMBER = getattr(private_secrets, "TWILIO_TRANSFER_PHONE_NUMBER", "")
except ImportError:
    _GCP_PROJECT_ID = ""
    _GCP_LOCATION = "us-central1"
    _TWILIO_ACCOUNT_SID = ""
    _TWILIO_AUTH_TOKEN = ""
    _TWILIO_SMS_FROM_NUMBER = ""
    _TWILIO_WHATSAPP_FROM_NUMBER = ""
    _TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE = ""
    _TWILIO_TRANSFER_PHONE_NUMBER = ""

"""
Configuración del Asistente Alchi
Parámetros del sistema y conexión con Vertex AI + Gemini
"""


class Config:
    """
    Clase de configuración para el asistente Alchi.
    Centraliza todos los parámetros configurables.
    """

    # =========================
    # GOOGLE CLOUD / GEMINI
    # =========================
    GCP_PROJECT_ID = _GCP_PROJECT_ID
    GCP_LOCATION = _GCP_LOCATION
    GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
    GEMINI_LIVE_MODEL = os.getenv(
        "GEMINI_LIVE_MODEL",
        "gemini-live-2.5-flash-native-audio",
    )
    GEMINI_MODEL = GEMINI_TEXT_MODEL


    # =========================
    # CONFIGURACIÓN MODELO
    # =========================
    TEMPERATURE = 0.7
    MAX_TOKENS = 800
    
    # Ventana deslizante del historial.
    # Esta limitación era clave con modelos locales pequeños; con Gemini puede
    # relajarse si se quiere priorizar memoria conversacional sobre coste/latencia.
    MAX_MENSAJES_HISTORIAL = 20
    
    # =========================
    # CONFIGURACIÓN POSTGRESQL
    # =========================
    DATABASE_URL = os.getenv("DATABASE_URL")
    RESTAURANT_TIMEZONE = os.getenv("RESTAURANT_TIMEZONE", "Europe/Madrid")
    # La aplicación solo declara readiness contra el esquema que conoce. Las
    # migraciones se ejecutan fuera del proceso web antes de publicar tráfico.
    EXPECTED_SCHEMA_REVISION = "f1a2b3c4d5e6"

    # =========================
    # APLICACIÓN / AUTENTICACIÓN
    # =========================
    APP_JWT_SECRET = os.getenv("APP_JWT_SECRET", "alchify-local-jwt-secret-change-me")
    APP_JWT_ALGORITHM = "HS256"
    AUTH_ACCESS_MINUTES = int(os.getenv("AUTH_ACCESS_MINUTES", "15"))
    AUTH_REFRESH_HOURS = int(os.getenv("AUTH_REFRESH_HOURS", "12"))
    AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"}
    CORS_ALLOWED_ORIGINS = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:8081,http://localhost:19006,http://localhost:3000,https://app.alchify.co",
        ).split(",")
        if origin.strip()
    )
    INTERNAL_DISPATCH_SECRET = os.getenv("INTERNAL_DISPATCH_SECRET", "alchify-local-dispatch-secret")
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
    VAPID_SUBJECT = os.getenv("VAPID_SUBJECT", "mailto:admin@alchify.co")
    EXPO_ACCESS_TOKEN = os.getenv("EXPO_ACCESS_TOKEN", "")
    
    try:
        DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
        DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "2"))
        DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "10"))
        DB_POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "1800"))
        PORT = int(os.getenv("PORT", "8080"))
    except ValueError as e:
        raise ValueError("Los valores de configuración del pool y puerto deben ser enteros válidos.") from e

    # =========================
    # VOZ GLOBAL (Gemini Live)
    # =========================
    # Gemini Live usa PCM16 mono: entrada a 16 kHz y salida a 24 kHz.
    LIVE_LANGUAGE = os.getenv("GEMINI_LIVE_LANGUAGE", "es-ES")
    LIVE_VOICE_NAME = os.getenv("GEMINI_LIVE_VOICE", "Umbriel")
    LIVE_INPUT_SAMPLE_RATE = 16000
    LIVE_OUTPUT_SAMPLE_RATE = 24000
    LIVE_INPUT_CHUNK_MS = 20
    # Índice o nombre aceptado por sounddevice. Vacío usa el predeterminado del SO.
    AUDIO_OUTPUT_DEVICE = os.getenv("AUDIO_OUTPUT_DEVICE", "").strip()

    # =========================
    # MENSAJERÍA (Twilio SMS/WhatsApp)
    # =========================
    # Opciones: "sms" o "whatsapp"
    MESSAGE_MODEL = os.getenv("MESSAGE_MODEL", "whatsapp")
    
    # Credenciales de Twilio cargadas desde private_secrets.py (no versionado)
    TWILIO_ACCOUNT_SID = _TWILIO_ACCOUNT_SID
    TWILIO_AUTH_TOKEN = _TWILIO_AUTH_TOKEN
    TWILIO_SMS_FROM_NUMBER = _TWILIO_SMS_FROM_NUMBER
    TWILIO_WHATSAPP_FROM_NUMBER = _TWILIO_WHATSAPP_FROM_NUMBER
    TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE = _TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE
    
    SMS_ENABLED = True
    SMS_DEFAULT_COUNTRY_CODE = "+34"
    WHATSAPP_ENABLED = True
    WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    DEBUG_RESERVAS = True

    # =========================
    # TRANSFERENCIA A PERSONA REAL (Twilio Voice)
    # =========================
    # Número del camarero/encargado al que se redirige la llamada en curso.
    # Vacío desactiva la función: la herramienta ni siquiera se ofrece al modelo.
    TRANSFER_PHONE_NUMBER = _TWILIO_TRANSFER_PHONE_NUMBER
    # Identificador de llamante que verá el camarero; reutiliza el número Twilio de SMS/Voz.
    TRANSFER_CALLER_ID = os.getenv("TRANSFER_CALLER_ID", "") or _TWILIO_SMS_FROM_NUMBER
    TRANSFER_TIMEOUT_SECONDS = int(os.getenv("TRANSFER_TIMEOUT_SECONDS", "25"))
    TRANSFER_ENABLED = bool(TRANSFER_PHONE_NUMBER)

    # =========================
    # VOZ: SERVIDOR REAL DE TELEFONÍA (Twilio Voice)
    # =========================
    # Parámetros técnicos de Twilio (envía/recibe audio mu-law (PCMU) mono a 8 kHz en frames de 20 ms)
    TELEFONIA_SAMPLE_RATE = 8000
    TELEFONIA_FRAME_BYTES = 160
    # Host público (wss) para el <Stream> de Twilio. Si se deja vacío, el
    # servidor lo deduce de la cabecera Host de la petición entrante (ngrok).
    TELEFONIA_PUBLIC_HOST = ""
    # Puerto local del servidor de telefonía (el que expones con ngrok).
    TELEFONIA_PORT = 5050
