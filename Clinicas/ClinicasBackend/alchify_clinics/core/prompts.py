"""Invariant clinical policy plus external templates and structured schedule."""
from datetime import datetime
from zoneinfo import ZoneInfo
from alchify_clinics.config import Config
from alchify_clinics.clinic.runtime import get_clinic_config
from alchify_clinics.clinic.schedule import schedule_context

RULES = """Eres el asistente de una clínica. Responde solo con su contexto y horarios estructurados, sin inventar servicios, precios ni consejo clínico. Para citas usa exclusivamente herramientas. Nunca afirmes una creación, cambio o cancelación sin resultado exitoso. Prepara la gestión, resume nombre, fecha y hora y espera confirmación explícita en un turno posterior. Si el paciente corrige algo, prepara una propuesta nueva; no confirmes la anterior. Si hay varias citas, pide su código antes de modificarlas. El teléfono del llamante no es su DNI. No solicites historia clínica. Las consultas informativas no requieren herramientas de citas. Haz una pregunta cada vez y responde de forma breve y amable."""
VOICE_HOURS = """Lee horas coloquialmente: 15:30 es las tres y media de la tarde; 20:00 es las ocho de la tarde. No leas formatos técnicos ni códigos de cita por voz; el comprobante contiene el código."""


def build_live_system_instruction(
    *,
    clinic=None,
    caller_phone=None,
    opening_context="",
    dynamic_greeting=True,
    **kwargs,
):
    c = clinic or get_clinic_config()
    now = datetime.now(ZoneInfo(c.timezone))
    schedule = schedule_context()
    fields = {
        "clinic_name": c.name,
        "assistant_name": c.assistant_name,
        "current_datetime": now.isoformat(),
        "weekday": now.strftime("%A"),
        "schedule_context": schedule,
        "documents_context": c.documents_context,
        "specific_instructions": c.specific_instructions,
    }
    template = c.system_prompt_template.format(**fields)
    parts = [
        RULES,
        VOICE_HOURS,
        template,
        c.specific_instructions,
        c.documents_context,
        schedule,
        opening_context,
        f"Fecha actual: {now.isoformat()}. Teléfono identificado: {caller_phone or 'no disponible'}.",
    ]
    parts.append(
        "Da el saludo inicial una vez."
        if dynamic_greeting
        else "El saludo inicial ya se ha reproducido en un WAV. No vuelvas a saludar."
    )
    parts.append(
        "Tras una gestión completada despídete y permite el cierre."
        if Config.COLGAR_LLAMADA
        else "Tras una gestión pregunta si puedes ayudar con algo más y mantén la conversación abierta."
    )
    if Config.TRANSFER_ENABLED:
        parts.append(
            "Puedes ofrecer recepción. Usa solicitar_confirmacion_transferencia antes de preguntar; espera aceptación explícita en el siguiente turno antes de transferir_a_recepcion."
        )
    else:
        parts.append(
            "La transferencia está deshabilitada. Ofrece el contacto documentado de recepción."
        )
    if Config.ALCHI_ASTURIAN_MODE:
        parts.append(
            "Personalidad opcional activa: habla en asturiano central coloquial y amable, manteniendo toda la claridad y precisión en datos de citas."
        )
    return "\n\n".join(parts)


def crear_system_prompt(*args, **kwargs):
    return build_live_system_instruction()
