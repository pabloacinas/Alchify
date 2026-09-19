"""Política determinista para respuestas posteriores a herramientas Live."""

from __future__ import annotations

from typing import Any

from .tooling import CONFIRMATION_TOOLS, LiveToolName, tool_name


_FIELD_LABELS = {
    "fecha": "la fecha",
    "hora": "la hora",
    "personas": "el número de personas",
    "ubicacion": "la zona",
    "nombre": "el nombre",
    "telefono": "el teléfono",
}

_CORRECTIVE_QUESTIONS = {
    "fecha": "¿Para qué fecha quieres reservar?",
    "hora": "¿A qué hora quieres reservar?",
    "personas": "¿Para cuántas personas sería?",
    "ubicacion": "¿En qué zona quieres reservar?",
    "nombre": "¿A nombre de quién hago la reserva?",
    "telefono": "¿Qué teléfono de contacto utilizamos?",
}

_SECRET_CONFIRMATION_FIELDS = frozenset({
    "codigo", "nuevo_codigo", "codigo_confirmacion",
})


def correction_after_tool_failure(name: str, payload: Any) -> str | None:
    """Devuelve la instrucción correctiva solo para un resultado estructurado.

    Los handlers de dominio devuelven estados, nunca frases para Gemini. Esta
    capa es la única que convierte un estado bloqueante en una instrucción de
    recuperación para el modelo.
    """
    if not isinstance(payload, dict):
        return None
    status = payload.get("estado")
    missing = list(payload.get("datos_faltantes") or [])
    name = tool_name(name)

    if status == "grupo_supera_limite":
        if payload.get("transferencia_disponible"):
            return (
                "No se ha comprobado disponibilidad ni creado una reserva. Di exactamente: "
                "'Para grupos de ese tamaño no puedo gestionar la reserva automáticamente. "
                "Te recomiendo hablar con el restaurante. ¿Quieres que te pase con el equipo?'"
            )
        return (
            "No se ha comprobado disponibilidad ni creado una reserva. Di exactamente: "
            "'Para grupos de ese tamaño no puedo gestionar la reserva automáticamente. "
            "Te recomiendo contactar directamente con el restaurante.'"
        )

    if name == LiveToolName.CHECK_AVAILABILITY and status == "datos_ambiguos" and missing:
        field = _FIELD_LABELS.get(missing[0], missing[0])
        return (
            f"Hay más de una opción para {field} y la disponibilidad NO se ha comprobado. "
            "Pide al cliente que elija una sola opción antes de volver a consultar."
        )

    if name == LiveToolName.CHECK_AVAILABILITY and missing:
        field = _FIELD_LABELS.get(missing[0], missing[0])
        return (
            "La disponibilidad NO se ha comprobado: faltan datos reales del cliente. "
            "No digas que no hay sitio. Di exactamente: "
            f"'Antes de comprobar la disponibilidad necesito {field}. ¿Puedes indicármelo?'"
        )

    if name == LiveToolName.PREPARE_RESERVATION and status != "propuesta_preparada":
        if missing:
            field = missing[0]
            question = _CORRECTIVE_QUESTIONS.get(
                field,
                f"¿Puedes indicarme {_FIELD_LABELS.get(field, field)}?",
            )
            return (
                "No se ha creado ninguna propuesta y la reserva NO está confirmada. "
                f"Di exactamente: '{question}'"
            )
        if payload.get("disponible") is False or status == "sin_disponibilidad":
            return (
                "No se ha creado ninguna propuesta. Di exactamente: "
                "'No hay disponibilidad para esos datos. ¿Quieres probar otra hora o zona?'"
            )
        return (
            "No se ha creado ninguna propuesta y la reserva NO está confirmada. "
            "Di exactamente: 'No he podido preparar la reserva. Voy a revisar los datos contigo.'"
        )

    if name not in CONFIRMATION_TOOLS or payload.get("exito") is True:
        return None
    if status == "confirmacion_ambigua":
        return (
            "El intento de confirmación fue rechazado porque la respuesta era ambigua. "
            "La reserva NO está confirmada. Di exactamente: "
            "'Perdona, necesito un sí o un no claro. ¿Confirmas la reserva?'"
        )
    if status == "confirmacion_rechazada":
        return (
            "El cliente rechazó o corrigió los datos. La reserva NO está confirmada. "
            "Pregúntale brevemente qué dato desea cambiar y no vuelvas a confirmar "
            "hasta preparar y presentar una propuesta corregida."
        )
    if status in {"propuesta_no_encontrada", "propuesta_no_presentada"}:
        return (
            "No existe una propuesta válida y la reserva NO está confirmada. "
            "Di exactamente: 'La reserva todavía no está confirmada. Necesito "
            "volver a preparar los datos antes de pedírtelo de nuevo.'"
        )
    return (
        f"La confirmación falló con estado {status or 'desconocido'} y la reserva NO está confirmada. "
        "Di exactamente: 'No he podido confirmar la reserva. Voy a revisar los datos contigo.'"
    )


def public_tool_payload(name: str, payload: Any) -> Any:
    """Oculta secretos operativos que Gemini no necesita verbalizar."""
    if (
        tool_name(name) == LiveToolName.CHECK_AVAILABILITY
        and isinstance(payload, dict)
        and payload.get("disponible") is True
    ):
        # El modelo ya conoce los datos que aportó el cliente; devolverlos de
        # nuevo favorece recapitulaciones largas tras una respuesta positiva.
        return {
            "estado": payload.get("estado", "disponible"),
            "disponible": True,
            "siguiente_paso": "di solo que hay disponibilidad y pide el siguiente dato pendiente",
        }
    if (
        tool_name(name) in CONFIRMATION_TOOLS
        and isinstance(payload, dict)
        and payload.get("exito") is True
    ):
        return {
            key: value
            for key, value in payload.items()
            if key not in _SECRET_CONFIRMATION_FIELDS
        }
    return payload
