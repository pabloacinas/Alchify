"""Capa de mensajería: enruta las funciones entre SMS o WhatsApp."""
from alchify.config import Config
from . import sms, whatsapp

def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion=""):
    """Enruta el envío de comprobante según MESSAGE_MODEL configurado."""
    model = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower()
    if model == "sms":
        return sms.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion)
    else:
        return whatsapp.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion)

def enviar_cancelacion_async(telefono, nombre=None):
    """Enruta el envío de cancelación según MESSAGE_MODEL configurado."""
    model = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower()
    if model == "sms":
        return sms.enviar_cancelacion_async(telefono, nombre)
    else:
        return whatsapp.enviar_cancelacion_async(telefono, nombre)


def _estado_canal(telefono):
    model = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower()
    modulo = sms if model == "sms" else whatsapp
    habilitado = Config.SMS_ENABLED if model == "sms" else Config.WHATSAPP_ENABLED
    remitente = Config.TWILIO_SMS_FROM_NUMBER if model == "sms" else Config.TWILIO_WHATSAPP_FROM_NUMBER
    if not habilitado or not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN or not remitente:
        return model, modulo, "canal_no_configurado"
    if not modulo._normalizar_telefono(telefono):
        return model, modulo, "telefono_no_valido"
    return model, modulo, None


def solicitar_comprobante_reserva(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion=""):
    """Intenta programar un aviso y devuelve un resultado serializable para la API."""
    model, _modulo, error = _estado_canal(telefono)
    if error:
        return {"solicitado": True, "aceptado": False, "canal": model, "error": error}
    try:
        enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion)
        return {"solicitado": True, "aceptado": True, "canal": model, "error": None}
    except Exception:
        return {"solicitado": True, "aceptado": False, "canal": model, "error": "envio_no_programado"}


def solicitar_cancelacion(telefono, nombre=None):
    model, _modulo, error = _estado_canal(telefono)
    if error:
        return {"solicitado": True, "aceptado": False, "canal": model, "error": error}
    try:
        enviar_cancelacion_async(telefono, nombre)
        return {"solicitado": True, "aceptado": True, "canal": model, "error": None}
    except Exception:
        return {"solicitado": True, "aceptado": False, "canal": model, "error": "envio_no_programado"}

__all__ = [
    "enviar_comprobante_reserva_async",
    "enviar_cancelacion_async",
    "solicitar_comprobante_reserva",
    "solicitar_cancelacion",
]
