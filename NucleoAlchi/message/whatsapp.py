"""Envío de mensajes de confirmación de reserva vía Twilio WhatsApp (asíncrono)."""
import re
import threading
import unicodedata

from config import Config


def _normalizar_telefono(telefono):
    """Devuelve el número en formato E.164. Asume España (+34) si no hay prefijo."""
    if not telefono:
        return None
    limpio = re.sub(r"[\s\-\(\)]", "", str(telefono))
    if limpio.startswith("+"):
        return limpio
    if limpio.startswith("00"):
        return "+" + limpio[2:]
    if len(limpio) == 9 and limpio[0] in "6789":
        return Config.SMS_DEFAULT_COUNTRY_CODE + limpio
    return None


def _quitar_acentos(texto):
    if not texto:
        return ""
    return ''.join(c for c in unicodedata.normalize('NFD', str(texto)) if unicodedata.category(c) != 'Mn')


def _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion):
    nombre_limpio = _quitar_acentos(nombre)
    return (
        f"🔥 ¡Reserva confirmada en Alchi Burger, {nombre_limpio}! Hemos reservado tu mesa para el "
        f"{fecha} a las {hora} ({personas} pax).\n\n"
        f"Tu código de reserva es: *{codigo_confirmacion}*.\n\n"
        f"Si en algún momento necesitas anular tu reserva, simplemente responde *CANCELAR* a este mensaje.\n\n"
        f"¡Nos vemos en Alchi Burger!"
    )


def _construir_mensaje_cancelada():
    return (
        "🚫 Reserva cancelada. Si cambias de opinión, llámanos para hacer "
        "una nueva reserva. ¡Hasta pronto!"
    )


def _enviar(numero_destino, mensaje):
    sid = Config.TWILIO_ACCOUNT_SID
    token = Config.TWILIO_AUTH_TOKEN
    remitente = Config.TWILIO_WHATSAPP_FROM_NUMBER

    if not (sid and token and remitente):
        print("[WhatsApp] Configura TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN y TWILIO_WHATSAPP_FROM_NUMBER en config.py. Envío omitido.")
        return

    try:
        from twilio.rest import Client
    except ImportError:
        print("[WhatsApp] Falta la librería 'twilio'. Instala con: pip install twilio")
        return

    try:
        client = Client(sid, token)
        from_whatsapp = remitente if remitente.startswith('whatsapp:') else f"whatsapp:{remitente}"
        to_whatsapp = numero_destino if numero_destino.startswith('whatsapp:') else f"whatsapp:{numero_destino}"
        msg = client.messages.create(body=mensaje, from_=from_whatsapp, to=to_whatsapp)
        print(f"[WhatsApp] Enviado a {numero_destino} (sid={msg.sid})")
    except Exception as e:
        print(f"[WhatsApp] Error enviando a {numero_destino}: {e}")


def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion):
    """Envía el WhatsApp con el resguardo confirmando la reserva y el código (incluyendo instrucción para CANCELAR si es necesario)."""
    if not Config.SMS_ENABLED:
        print(f"\n[TEST/WhatsApp DESACTIVADO] Comprobante de reserva enviado a {nombre} para el {fecha} a las {hora}, código: {codigo_confirmacion}\n")
        return

    destino = _normalizar_telefono(telefono)
    if not destino:
        print(f"[WhatsApp] Teléfono no válido para envío: {telefono!r}")
        return

    hilo = threading.Thread(
        target=_enviar,
        args=(destino, _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion)),
        daemon=True,
    )
    hilo.start()


def enviar_cancelacion_async(telefono):
    """Envía un WhatsApp confirmando la cancelación de la reserva."""
    if not Config.SMS_ENABLED:
        print(f"\n[TEST/WhatsApp DESACTIVADO] Cancelación de reserva enviada\n")
        return

    destino = _normalizar_telefono(telefono)
    if not destino:
        print(f"[WhatsApp] Teléfono no válido para envío: {telefono!r}")
        return

    hilo = threading.Thread(
        target=_enviar,
        args=(destino, _construir_mensaje_cancelada()),
        daemon=True,
    )
    hilo.start()
