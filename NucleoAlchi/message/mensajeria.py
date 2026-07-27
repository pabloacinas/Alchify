"""Capa de abstracción para la mensajería (SMS o WhatsApp)."""
from config import Config
from . import sms
from . import whatsapp

def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion=None):
    """Enruta el comprobante de reserva al modelo seleccionado (WhatsApp o SMS)."""
    modelo = Config.MESSAGE_MODEL.lower()
    if modelo == "whatsapp":
        whatsapp.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)
    else:
        sms.enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)

def enviar_cancelacion_async(telefono):
    """Envía confirmación de cancelación (solo aplica en modo WhatsApp)."""
    modelo = Config.MESSAGE_MODEL.lower()
    if modelo == "whatsapp":
        whatsapp.enviar_cancelacion_async(telefono)
