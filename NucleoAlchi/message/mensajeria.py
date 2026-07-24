"""Capa de abstracción para la mensajería (SMS o WhatsApp)."""
from config import Config
from . import sms
from . import whatsapp

def enviar_solicitud_confirmacion_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion=None):
    """Enruta la solicitud de confirmación al modelo seleccionado.
    
    En modo WhatsApp: no se envía código (el usuario confirma respondiendo al mensaje).
    En modo SMS: se envía el código de confirmación en el mensaje.
    """
    modelo = Config.MESSAGE_MODEL.lower()
    if modelo == "whatsapp":
        # WhatsApp: el usuario confirma respondiendo CONFIRMAR/CANCELAR, no necesita código
        whatsapp.enviar_solicitud_confirmacion_async(nombre, fecha, hora, personas, telefono)
    else:
        sms.enviar_solicitud_confirmacion_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)

def enviar_confirmacion_final_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion=None):
    """Enruta la confirmación final al modelo seleccionado.
    
    En modo WhatsApp: incluye el código de reserva para futuras gestiones.
    En modo SMS: no incluye código (ya lo tiene del mensaje anterior).
    """
    modelo = Config.MESSAGE_MODEL.lower()
    if modelo == "whatsapp":
        whatsapp.enviar_confirmacion_final_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion)
    else:
        sms.enviar_confirmacion_final_async(nombre, fecha, hora, personas, telefono)

def enviar_cancelacion_async(telefono):
    """Envía confirmación de cancelación (solo aplica en modo WhatsApp)."""
    modelo = Config.MESSAGE_MODEL.lower()
    if modelo == "whatsapp":
        whatsapp.enviar_cancelacion_async(telefono)
