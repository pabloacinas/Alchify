import os

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in os.sys.path:
    os.sys.path.insert(0, _PROJECT_ROOT)

try:
    import private_secrets
    _GCP_PROJECT_ID = getattr(private_secrets, "GCP_PROJECT_ID", "")
    _GCP_LOCATION = getattr(private_secrets, "GCP_LOCATION", "us-central1")
    _TWILIO_ACCOUNT_SID = getattr(private_secrets, "TWILIO_ACCOUNT_SID", "")
    _TWILIO_AUTH_TOKEN = getattr(private_secrets, "TWILIO_AUTH_TOKEN", "")
    _TWILIO_SMS_FROM_NUMBER = getattr(private_secrets, "TWILIO_SMS_FROM_NUMBER", "")
    _TWILIO_WHATSAPP_FROM_NUMBER = getattr(private_secrets, "TWILIO_WHATSAPP_FROM_NUMBER", "")
except ImportError:
    _GCP_PROJECT_ID = ""
    _GCP_LOCATION = "us-central1"
    _TWILIO_ACCOUNT_SID = ""
    _TWILIO_AUTH_TOKEN = ""
    _TWILIO_SMS_FROM_NUMBER = ""
    _TWILIO_WHATSAPP_FROM_NUMBER = ""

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
    
    # Configuración de Base de Datos Real (SQLite)
    DB_SQLITE_PATH = os.path.join(_PROJECT_ROOT, "database", "alchi_restaurante.db")
    SCHEMA_SQL_PATH = os.path.join(_PROJECT_ROOT, "NucleoAlchi", "database", "schema.sql")
    
    # Archivos
    ARCHIVO_PDF = os.path.join("Recursos", "Carta de Alchi Burger.pdf")
    ARCHIVO_CARTA_MD = os.path.join("Recursos", "carta_cache.md")  # Archivo de caché para el texto extraído
    ARCHIVO_HORARIO_PDF = os.path.join("Recursos", "horario.pdf")
    ARCHIVO_HORARIO_MD = os.path.join("Recursos", "horario_cache.md")


    # =========================
    # VOZ GLOBAL (STT + TTS)
    # =========================
    # Backend "legacy": STT -> Gemini textual -> TTS.
    # Backend "gemini_live": audio bidireccional nativo (opt-in).
    VOICE_BACKEND = os.getenv("VOICE_BACKEND", "legacy").strip().lower()

    # Speech-to-Text
    STT_LANGUAGE = "es-ES"
    STT_MODEL = "latest_long"            # alternativa: "chirp_2" para baja latencia
    STT_SAMPLE_RATE = 16000              # Hz, mono int16 desde el micro

    # Gemini Live usa PCM16 mono: entrada a 16 kHz y salida a 24 kHz.
    LIVE_LANGUAGE = os.getenv("GEMINI_LIVE_LANGUAGE", "es-ES")
    LIVE_VOICE_NAME = os.getenv("GEMINI_LIVE_VOICE", "Orus")
    LIVE_INPUT_SAMPLE_RATE = 16000
    LIVE_OUTPUT_SAMPLE_RATE = 24000
    LIVE_INPUT_CHUNK_MS = 20
    # Índice o nombre aceptado por sounddevice. Vacío usa el predeterminado del SO.
    AUDIO_OUTPUT_DEVICE = os.getenv("AUDIO_OUTPUT_DEVICE", "").strip()

    # Text-to-Speech (Global para Terminal, Servidor y Telefonía)
    TTS_ENGINE = "google"                # Opciones: "google" o "edge-tts"
    VOZ_GOOGLE_CLOUD_TTS = "es-ES-Chirp3-HD-Charon" # Nombre completo de la voz de Google Cloud
    VOZ_EDGE_TTS = "es-ES-AlvaroNeural"
    
    TTS_LANGUAGE = "es-ES"
    TTS_SAMPLE_RATE = 24000              # Sample rate de reproducción local (altavoz de tu PC)

    # Comportamiento conversacional global
    VOZ_FRASE_MIN_CHARS = 40             # tamaño mínimo de buffer para flushear frase sin puntuación
    VOZ_SALUDO_INICIAL = "¡Hola! Bienvenido a Alchi Burger, ¿En qué puedo ayudarle?"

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
    
    SMS_ENABLED = True
    SMS_DEFAULT_COUNTRY_CODE = "+34"
    DEBUG_RESERVAS = True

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

