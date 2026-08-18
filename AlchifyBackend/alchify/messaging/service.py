"""Capa de mensajería: enruta las funciones entre SMS o WhatsApp."""
from alchify.config import Config
from . import sms, whatsapp

def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion):
    """Enruta el envío de comprobante según MESSAGE_MODEL configurado."""
    model = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower()
    if model == "sms":
        sms.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)
    else:
        whatsapp.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)

def enviar_cancelacion_async(telefono, nombre=None):
    """Enruta el envío de cancelación según MESSAGE_MODEL configurado."""
    model = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower()
    if model == "sms":
        sms.enviar_cancelacion_async(telefono, nombre)
    else:
        whatsapp.enviar_cancelacion_async(telefono, nombre)

__all__ = ["enviar_comprobante_reserva_async", "enviar_cancelacion_async"]
