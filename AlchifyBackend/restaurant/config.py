"""Datos y reglas específicas de Alchi Burger.

Este módulo es la única fuente de verdad para la personalización de un
restaurante. No carga configuraciones dinámicas: cada restaurante conserva su
propio repositorio y edita estos valores directamente.
"""

from pathlib import Path


RESTAURANT_NAME = "Alchi Burger"
ASSISTANT_NAME = "Alchi"

LOCATIONS = (
    {"id": "1", "nombre": "Comedor"},
    {"id": "2", "nombre": "Terraza"},
)

RESERVATION_DURATION_HOURS = 1
MAX_PARTY_SIZE = 40
CLOSED_WEEKDAYS = (0, 1)  # lunes, martes
LUNCH_START = "13:00"
LUNCH_END = "15:30"
DINNER_START = "20:30"
DINNER_END = "23:00"

RESOURCES_DIR = Path(__file__).resolve().parent / "resources"
MENU_PDF_PATH = RESOURCES_DIR / "carta.pdf"
MENU_CACHE_PATH = RESOURCES_DIR / "carta_cache.md"
SCHEDULE_PDF_PATH = RESOURCES_DIR / "horario.pdf"
SCHEDULE_CACHE_PATH = RESOURCES_DIR / "horario_cache.md"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
GREETING_AUDIO_BY_VOICE = {
    "charon": ASSETS_DIR / "greeting_charon.wav",
    "umbriel": ASSETS_DIR / "greeting_umbriel.wav",
}


def greeting_audio_path(voice_name):
    """Devuelve el saludo pregrabado disponible para una voz, si existe."""
    return GREETING_AUDIO_BY_VOICE.get(str(voice_name or "").lower())

INITIAL_GREETING = "¡Hola! Bienvenido a Alchi Burger, ¿En qué puedo ayudarle?"
RESERVATION_FAREWELL = "¡Muchas gracias por elegir Alchi Burger, hasta pronto!"
PHONE_RESERVATION_FAREWELL = (
    "Estupendo, tu reserva queda confirmada. Te acabamos de enviar un resguardo "
    "y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi "
    "Burger y hasta pronto!"
)
SMS_RESERVATION_TEMPLATE = (
    "Alchi Burger: Reserva ok. {fecha} {hora}, {personas}pax. "
    "Titular:{nombre} Cod:{codigo}"
)
SMS_CANCELLATION_MESSAGE = "Alchi Burger: Reserva cancelada."
WHATSAPP_RESERVATION_TEMPLATE = (
    "🔥 ¡Reserva confirmada en Alchi Burger, {nombre}! Hemos reservado tu mesa "
    "para el {fecha} a las {hora}, para {personas} personas.\n\n"
    "Código de reserva: {codigo}\n\n¡Nos vemos en Alchi Burger!"
)
