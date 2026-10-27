"""Capa de mensajería con selección de canal y fallback."""

from alchify.config import Config

from . import sms, whatsapp


CHANNELS = ("sms", "whatsapp")


def canal_configurado() -> str | None:
    """Devuelve el canal principal o ``None`` cuando los avisos están desactivados."""
    channel = str(getattr(Config, "MESSAGE_CHANNEL", "") or "").strip().lower()
    return channel if channel in CHANNELS else None


def canal_para_cliente() -> str | None:
    channel = canal_configurado()
    return {"sms": "SMS", "whatsapp": "WhatsApp"}.get(channel)


def _canal_habilitado(channel: str) -> bool:
    return bool(Config.SMS_ENABLED if channel == "sms" else Config.WHATSAPP_ENABLED)


def _modulo(channel: str):
    return sms if channel == "sms" else whatsapp


def _resultado_fallido(error: str, *, channel: str | None = None) -> dict:
    return {"ok": False, "error": error, "permanent": True, "channel": channel}


def _enviar_con_fallback(method: str, args: tuple, preferred_channel: str | None = None, kwargs: dict | None = None) -> dict:
    primary = preferred_channel if preferred_channel in CHANNELS else canal_configurado()
    if primary is None:
        return _resultado_fallido("canal_no_configurado")

    ordered_channels = (primary, "whatsapp" if primary == "sms" else "sms")
    last_result = _resultado_fallido("canal_no_configurado", channel=primary)
    attempted_channels = []
    had_temporary_failure = False

    for channel in ordered_channels:
        if not _canal_habilitado(channel):
            continue
        attempted_channels.append(channel)
        try:
            result = getattr(_modulo(channel), method)(*args, **(kwargs or {}))
        except Exception as error:
            result = {"ok": False, "error": type(error).__name__, "permanent": False}
        if not isinstance(result, dict):
            result = {
                "ok": False,
                "error": "resultado_proveedor_invalido",
                "permanent": False,
            }
        result = {**result, "channel": channel, "attempted_channels": list(attempted_channels)}
        if result.get("ok"):
            return result
        had_temporary_failure = had_temporary_failure or not result.get("permanent", False)
        last_result = result

    if had_temporary_failure:
        last_result = {**last_result, "permanent": False}
    return last_result


def enviar_comprobante_reserva_async(
    nombre,
    fecha,
    hora,
    personas,
    telefono,
    codigo_confirmacion,
    ubicacion="",
    *,
    preferred_channel: str | None = None,
    observaciones: str | None = None,
):
    """Envía la confirmación por el canal principal y usa el alternativo si falla."""
    return _enviar_con_fallback(
        "enviar_comprobante_reserva_async",
        (nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion),
        preferred_channel,
        {"observaciones": observaciones} if observaciones is not None else None,
    )


def enviar_cancelacion_async(telefono, nombre=None, *, preferred_channel: str | None = None):
    """Envía la cancelación por el canal principal y usa el alternativo si falla."""
    return _enviar_con_fallback(
        "enviar_cancelacion_async",
        (telefono, nombre),
        preferred_channel,
    )


def _respuesta_solicitud(result: dict) -> dict:
    return {
        "solicitado": canal_configurado() is not None,
        "aceptado": bool(result.get("ok")),
        "canal": result.get("channel"),
        "error": None if result.get("ok") else result.get("error"),
    }


def solicitar_comprobante_reserva(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion="", observaciones=None):
    """Intenta enviar un comprobante y devuelve un resultado serializable para la API."""
    result = enviar_comprobante_reserva_async(
        nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion,
        observaciones=observaciones,
    )
    return _respuesta_solicitud(result)


def solicitar_cancelacion(telefono, nombre=None):
    result = enviar_cancelacion_async(telefono, nombre)
    return _respuesta_solicitud(result)


__all__ = [
    "canal_configurado",
    "canal_para_cliente",
    "enviar_comprobante_reserva_async",
    "enviar_cancelacion_async",
    "solicitar_comprobante_reserva",
    "solicitar_cancelacion",
]
