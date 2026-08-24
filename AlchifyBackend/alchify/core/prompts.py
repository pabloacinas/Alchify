"""Construcción segura del prompt desde la configuración externa."""

import datetime
from zoneinfo import ZoneInfo

from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import schedule_context


_CORE_RULES = """
[REGLAS INVARIANTES DEL SISTEMA]
- No inventes datos, ingredientes, alérgenos, horarios, disponibilidad ni enlaces.
- Usa exclusivamente el contexto proporcionado para preguntas sobre el restaurante.
- Las reservas solo se realizan dentro de los horarios de cocina configurados.
- Antes de crear, modificar o cancelar una reserva, recopila y confirma explícitamente todos los datos requeridos.
- Usa las herramientas del sistema para consultar disponibilidad y persistir operaciones; nunca afirmes que una operación terminó si la herramienta no devolvió éxito.
- Responde de forma breve, clara, amable y profesional y haz una sola pregunta de seguimiento cada vez.
""".strip()


def crear_system_prompt(contexto_carta="", contexto_horario="", modo_voz_live=False):
    """Renderiza el prompt externo y añade reglas técnicas no personalizables."""

    config = get_restaurant_config()
    now = datetime.datetime.now(ZoneInfo(config.timezone))
    weekday = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")[now.weekday()]
    documents = config.documents_context
    extras = "\n\n".join(value.strip() for value in (contexto_carta, contexto_horario) if value and value.strip())
    if extras and extras not in documents:
        documents = "\n\n".join(filter(None, (documents, extras)))
    rendered = config.system_prompt_template.format(
        restaurant_name=config.name,
        assistant_name=config.assistant_name,
        current_datetime=now.strftime("%Y-%m-%d %H:%M:%S %Z"),
        weekday=weekday,
        locations=" y ".join(item["nombre"] for item in config.locations),
        schedule_context=schedule_context(),
        documents_context=documents,
        specific_instructions=config.specific_instructions,
    )
    return f"{rendered.strip()}\n\n{_CORE_RULES}"
