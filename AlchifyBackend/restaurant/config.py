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

TABLES = (
    # Comedor (1)
    {"id": 1, "ubicacion_id": "1", "capacidad": 4},
    {"id": 2, "ubicacion_id": "1", "capacidad": 4},
    {"id": 3, "ubicacion_id": "1", "capacidad": 4},
    {"id": 4, "ubicacion_id": "1", "capacidad": 4},
    {"id": 5, "ubicacion_id": "1", "capacidad": 4},
    {"id": 6, "ubicacion_id": "1", "capacidad": 2},
    {"id": 7, "ubicacion_id": "1", "capacidad": 2},
    {"id": 8, "ubicacion_id": "1", "capacidad": 2},
    {"id": 9, "ubicacion_id": "1", "capacidad": 2},
    {"id": 10, "ubicacion_id": "1", "capacidad": 2},
    # Terraza (2)
    {"id": 11, "ubicacion_id": "2", "capacidad": 4},
    {"id": 12, "ubicacion_id": "2", "capacidad": 4},
    {"id": 13, "ubicacion_id": "2", "capacidad": 4},
    {"id": 14, "ubicacion_id": "2", "capacidad": 4},
    {"id": 15, "ubicacion_id": "2", "capacidad": 4},
)

RESERVATION_DURATION_HOURS = 1
MAX_PARTY_SIZE = 40

RESOURCES_DIR = Path(__file__).resolve().parent / "resources"
MENU_PDF_PATH = RESOURCES_DIR / "carta.pdf"
MENU_CACHE_PATH = RESOURCES_DIR / "carta_cache.md"
SCHEDULE_PDF_PATH = RESOURCES_DIR / "horario.pdf"
SCHEDULE_CACHE_PATH = RESOURCES_DIR / "horario_cache.md"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
GREETING_AUDIO_BY_VOICE = {
    "achernar": ASSETS_DIR / "greeting_achernar.wav",
    "achird": ASSETS_DIR / "greeting_achird.wav",
    "algenib": ASSETS_DIR / "greeting_algenib.wav",
    "algieba": ASSETS_DIR / "greeting_algieba.wav",
    "alnilam": ASSETS_DIR / "greeting_alnilam.wav",
    "aoede": ASSETS_DIR / "greeting_aoede.wav",
    "callirrhoe": ASSETS_DIR / "greeting_callirrhoe.wav",
    "charon": ASSETS_DIR / "greeting_charon.wav",
    "despina": ASSETS_DIR / "greeting_despina.wav",
    "erinome": ASSETS_DIR / "greeting_erinome.wav",
    "fenrir": ASSETS_DIR / "greeting_fenrir.wav",
    "gacrux": ASSETS_DIR / "greeting_gacrux.wav",
    "kore": ASSETS_DIR / "greeting_kore.wav",
    "laomedeia": ASSETS_DIR / "greeting_laomedeia.wav",
    "leda": ASSETS_DIR / "greeting_leda.wav",
    "orus": ASSETS_DIR / "greeting_orus.wav",
    "puck": ASSETS_DIR / "greeting_puck.wav",
    "pulcherrima": ASSETS_DIR / "greeting_pulcherrima.wav",
    "rasalgethi": ASSETS_DIR / "greeting_rasalgethi.wav",
    "sadachbia": ASSETS_DIR / "greeting_sadachbia.wav",
    "sadaltager": ASSETS_DIR / "greeting_sadaltager.wav",
    "schedar": ASSETS_DIR / "greeting_schedar.wav",
    "sulafat": ASSETS_DIR / "greeting_sulafat.wav",
    "umbriel": ASSETS_DIR / "greeting_umbriel.wav",
    "vindemiatrix": ASSETS_DIR / "greeting_vindemiatrix.wav",
    "zephyr": ASSETS_DIR / "greeting_zephyr.wav",
    "zubenelgenubi": ASSETS_DIR / "greeting_zubenelgenubi.wav",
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
