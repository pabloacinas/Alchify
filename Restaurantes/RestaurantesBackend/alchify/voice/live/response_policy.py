"""Política determinista para respuestas posteriores a herramientas Live."""

from __future__ import annotations

from typing import Any

from alchify.config import Config
from alchify.restaurant.automation import assistant_group_threshold, booking_notice_minutes

from .tooling import CONFIRMATION_TOOLS, LiveToolName, tool_name


_FIELD_LABELS = {
    "fecha": "la fecha",
    "hora": "la hora",
    "personas": "el número de personas",
    "ubicacion": "la zona",
    "nombre": "el nombre",
    "telefono": "el teléfono",
}

_SECRET_CONFIRMATION_FIELDS = frozenset({
    "codigo", "nuevo_codigo", "codigo_confirmacion",
})


def _voice_safe_payload(value: Any) -> Any:
    """Oculta horas técnicas cuando ya existe su equivalente para voz.

    Los valores HH:MM siguen existiendo en el orquestador y en las llamadas a
    herramientas. Esta transformación afecta únicamente al payload que Gemini
    recibe como resultado de una tool, reduciendo la tentación de verbalizar el
    formato técnico sin añadir latencia ni regenerar audio.
    """
    if isinstance(value, list):
        cleaned = [_voice_safe_payload(item) for item in value]
        return value if all(a is b for a, b in zip(cleaned, value)) else cleaned
    if not isinstance(value, dict):
        return value

    result = {}
    changed = False
    for key, item in value.items():
        cleaned = _voice_safe_payload(item)
        result[key] = cleaned
        changed = changed or cleaned is not item
    if result.get("hora_para_voz"):
        if "hora" in result:
            result.pop("hora")
            changed = True
        if "hora_local" in result:
            result.pop("hora_local")
            changed = True
    if result.get("alternativas_para_voz"):
        if "alternativas" in result:
            result.pop("alternativas")
            changed = True
    return result if changed else value


def correction_after_tool_failure(name: str, payload: Any) -> str | None:
    """Devuelve la instrucción correctiva solo para un resultado estructurado.

    Los handlers de dominio devuelven estados, nunca frases para Gemini. Esta
    capa es la única que convierte un estado bloqueante en una instrucción de
    recuperación para el modelo.
    """
    if not isinstance(payload, dict):
        return None
    from alchify.pedidos.conversation import PEDIDO_TOOLS
    if payload.get('estado') in {'pedido_cocina_cerrada', 'pedido_no_programable'}:
        return ('No se ha preparado ni registrado un pedido. Explica el motivo real: ' +
                str(payload.get('respuesta') or payload['estado']) +
                ' No pidas productos ni datos personales y no presentes un resumen para confirmar. '
                'No ofrezcas mañana, otra hora, otra modalidad ni herramientas de reservas '
                'para eludir el bloqueo de pedidos. Si el cliente ha cambiado expresamente '
                'a reservar mesa, usa abandonar_gestion_pedido y continúa con la reserva: '
                'el cierre de pedidos no prohíbe gestionar reservas futuras. '
                'No repitas una herramienta con los mismos datos esperando otro resultado. '
                'No lo describas como un problema técnico.')
    if tool_name(name) in PEDIDO_TOOLS:
        # El resultado ya contiene datos pendientes y errores concretos. Una
        # regeneración del borrador añadía rondas de tools sin un nuevo turno.
        # El registro fallido conserva la protección de la operación crítica.
        if tool_name(name) == 'confirmar_pedido' and payload.get('exito') is not True:
            return ('No se ha registrado el pedido con este intento. No anuncies una referencia ni éxito. '
                    'Explica únicamente el resultado real: ' +
                    str(payload.get('respuesta') or payload.get('estado')))
        return None
    status = payload.get("estado")
    missing = list(payload.get("datos_faltantes") or [])
    name = tool_name(name)

    if status == "limite_reservas_por_llamada":
        return "Para hacer otra reserva tienes que iniciar una nueva llamada."
    if status in {"resultado_incierto", "estado_reserva_no_verificado"}:
        if name in {LiveToolName.PREPARE_RESERVATION, LiveToolName.CONFIRM_RESERVATION}:
            return "Hay que verificar el estado de la reserva existente. No vuelvas a tramitar el alta."
    if status == "identidad_llamada_no_disponible":
        return "No se puede verificar la llamada para tramitar una reserva. Indica que vuelva a llamar."
    if name == LiveToolName.TRANSFER_TO_STAFF and payload.get("exito") is not True:
        if status == "transferencia_sin_confirmacion":
            return (
                "La transferencia NO se ha iniciado. No anuncies que vas a transferir. "
                "Pregunta si quiere que le pases con el personal y espera su aceptación "
                "antes de volver a usar transferir_a_camarero con confirmado_por_cliente=true."
            )
        return (
            "La transferencia NO se ha iniciado. No anuncies que vas a transferir ni "
            "que estás transfiriendo. Explica que ahora no puedes pasar la llamada "
            "y ofrece que contacte directamente con el restaurante."
        )

    if name == LiveToolName.VALIDATE_BOOKING_TIME and status in {"hora_invalida", "fecha_invalida", "fecha_ambigua"}:
        return (
            "No se ha consultado disponibilidad. Explica únicamente este motivo: "
            f"{payload.get('razon')}. Si fecha y día se contradicen, pide aclaración; "
            "en los demás casos pide otra fecha u hora. No pidas personas ni zona mientras "
            "siga este bloqueo, ni lo atribuyas a falta de mesas."
        )

    if status == "antelacion_insuficiente":
        alternatives = payload.get("alternativas_para_voz") or payload.get("alternativas") or []
        hour = payload.get("hora_para_voz") or "la hora solicitada"
        notice = (
            f"Por teléfono no puedo reservar con menos de {booking_notice_minutes()} "
            "minutos de antelación"
            if booking_notice_minutes() > 0
            else "Por teléfono no puedo reservar con tan poca antelación"
        )
        message = (
            "No se ha creado ni modificado la reserva. El bloqueo es por antelación mínima, "
            "no por falta de mesas. No digas que no hay disponibilidad. Explica de forma natural: "
            f"'{notice} para {hour}.' "
        )
        if alternatives:
            message += (
                f"Ofrece solo una o dos de estas horas verificadas: {', '.join(alternatives[:2])}. "
                "Espera a que el cliente elija; nunca elijas ni confirmes una alternativa por él. "
            )
        if payload.get("transferencia_disponible"):
            message += (
                "En esa misma respuesta, incluso si hay alternativas, ofrece pasarle con el "
                "restaurante si necesita la hora original para que lo consulte con ellos. "
                "Pregunta si acepta la transferencia y, si acepta, usa transferir_a_camarero con confirmado_por_cliente=true. "
                "Espera su aceptación en el turno "
                "siguiente antes de transferir. No prometas que el restaurante la aceptará."
            )
        else:
            message += "Si necesita la hora original, indica que contacte directamente con el restaurante; no ofrezcas transferir."
        return message

    if name == LiveToolName.CURRENT_TIME and status == "herramienta_no_autorizada":
        return (
            "La herramienta de fecha y hora no correspondía a la petición del cliente. "
            "No menciones la hora, la fecha ni el día actuales. Responde directamente a su "
            "última petición usando el contexto del restaurante; si la frase quedó incompleta, "
            "pídele brevemente que la repita."
        )

    if status == "grupo_supera_limite":
        limit = payload.get("limite")
        group = f"{limit} personas o más" if isinstance(limit, int) and limit > 0 else "ese tamaño"
        if payload.get("transferencia_disponible"):
            return (
                "No se ha comprobado disponibilidad ni creado una reserva. Di exactamente: "
                f"'Para grupos de {group} no puedo gestionar la reserva automáticamente. "
                "Te recomiendo hablar con el restaurante. ¿Quieres que te pase con el equipo?'"
            )
        return (
            "No se ha comprobado disponibilidad ni creado una reserva. Di exactamente: "
            f"'Para grupos de {group} no puedo gestionar la reserva automáticamente. "
            "Te recomiendo contactar directamente con el restaurante.'"
        )

    if name == LiveToolName.CHECK_AVAILABILITY and status == "datos_ambiguos" and missing:
        field = _FIELD_LABELS.get(missing[0], missing[0])
        return (
            f"Hay más de una opción para {field} y la disponibilidad NO se ha comprobado. "
            "Pide al cliente que elija una sola opción antes de volver a consultar."
        )

    if name == LiveToolName.CHECK_AVAILABILITY and status == "fecha_invalida":
        reason = str(payload.get("razon") or "La fecha solicitada no es válida.").strip()
        return (
            "La disponibilidad NO se ha comprobado. Comunica exactamente el motivo devuelto "
            f"por el calendario: '{reason}' Después pregunta si quiere reservar para otro día. "
            "No lo atribuyas a la hora ni digas que la cocina ya está cerrada."
        )

    if name == LiveToolName.CHECK_AVAILABILITY and missing:
        field = _FIELD_LABELS.get(missing[0], missing[0])
        return (
            "La disponibilidad NO se ha comprobado: faltan datos reales del cliente. "
            f"Pregunta de forma natural solo por {field}, usando la conversación completa. "
            "Conserva los demás datos conocidos y no vuelvas a pedirlos. "
            "No digas que no hay sitio."
        )

    if name == LiveToolName.PREPARE_RESERVATION and status != "propuesta_preparada":
        if missing:
            field = _FIELD_LABELS.get(missing[0], missing[0])
            return (
                "No se ha creado ninguna propuesta y la reserva NO está confirmada. "
                f"Pregunta de forma natural solo por {field}, conservando los demás datos conocidos."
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
    if isinstance(payload, dict) and payload.get("estado") == "antelacion_insuficiente":
        # El bloqueo de antelación no informa de la disponibilidad de mesas.
        # Conservamos el estado y las alternativas, sin la señal interna ambigua.
        return _voice_safe_payload({
            key: value for key, value in payload.items() if key != "disponible"
        })
    if (
        tool_name(name) == LiveToolName.CHECK_AVAILABILITY
        and isinstance(payload, dict)
        and payload.get("estado") == "solicitud_admisible"
        and payload.get("requiere_confirmacion_restaurante") is True
    ):
        # ``disponible`` es una señal interna para permitir preparar la
        # solicitud. No representa mesas comprobadas y resulta contradictoria
        # para el modelo junto a una confirmación todavía pendiente.
        return _voice_safe_payload({
            key: value for key, value in payload.items() if key != "disponible"
        })
    if (
        tool_name(name) in CONFIRMATION_TOOLS
        and isinstance(payload, dict)
        and payload.get("exito") is True
    ):
        return _voice_safe_payload({
            key: value
            for key, value in payload.items()
            if key not in _SECRET_CONFIRMATION_FIELDS
        })
    return _voice_safe_payload(payload)
