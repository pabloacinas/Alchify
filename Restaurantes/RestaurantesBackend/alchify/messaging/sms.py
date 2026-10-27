"""Envío de SMS de confirmación de reserva vía Twilio (asíncrono)."""
import re
import unicodedata

from alchify.config import Config
from alchify.billing.runtime import BillingUsageService, twilio_status_callback_url
from alchify.restaurant.runtime import get_restaurant_config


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


_GSM7_SIN_ESCAPE = frozenset(
    "\n\r" + "".join(chr(codepoint) for codepoint in range(32, 127) if chr(codepoint) not in "^{}\\[]~|")
)
_SMS_UN_SEGMENTO_GSM7 = 160


def _texto_gsm7(texto):
    """Normaliza a caracteres GSM-7 de un solo byte y evita UCS-2."""
    sin_acentos = _quitar_acentos(texto)
    return "".join(caracter for caracter in sin_acentos if caracter in _GSM7_SIN_ESCAPE)


def _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion, ubicacion):
    # Se acotan los campos libres para preservar todos los datos esenciales
    # dentro de los 160 caracteres de un SMS GSM-7.
    nombre_limpio = _texto_gsm7(nombre)[:32] or "cliente"
    ubicacion_limpia = _texto_gsm7(ubicacion)[:24] or "el restaurante"
    mensaje = get_restaurant_config().sms_reservation_template.format(
        fecha=fecha,
        hora=hora,
        personas=personas,
        nombre=nombre_limpio,
        codigo=codigo_confirmacion,
        ubicacion=ubicacion_limpia,
    )
    return _texto_gsm7(mensaje)[:_SMS_UN_SEGMENTO_GSM7]

def _construir_mensaje_cancelada(nombre=None):
    nombre_limpio = _texto_gsm7(nombre)[:32] or "cliente"
    return _texto_gsm7(get_restaurant_config().sms_cancellation_message.format(nombre=nombre_limpio))[:_SMS_UN_SEGMENTO_GSM7]


def _enviar(numero_destino, mensaje, *, delivery_context=None):
    sid = Config.TWILIO_ACCOUNT_SID
    token = Config.TWILIO_AUTH_TOKEN
    remitente = Config.TWILIO_SMS_FROM_NUMBER

    if not (sid and token and remitente):
        print("[SMS] Configura TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN y TWILIO_SMS_FROM_NUMBER en config.py. Envío omitido.")
        return {"ok": False, "error": "canal_no_configurado", "permanent": True}

    try:
        from twilio.rest import Client
    except ImportError:
        print("[SMS] Falta la librería 'twilio'. Instala con: pip install twilio")
        return {"ok": False, "error": "dependencia_twilio_ausente", "permanent": True}

    try:
        if delivery_context:
            from twilio.http.http_client import TwilioHttpClient
            client = Client(sid, token, http_client=TwilioHttpClient(timeout=2))
        else:
            client = Client(sid, token)
        kwargs = {"body": mensaje, "from_": remitente, "to": numero_destino}
        if callback_url := twilio_status_callback_url():
            kwargs["status_callback"] = callback_url + (f"?pedido_delivery={delivery_context[0]}&pedido_attempt={delivery_context[1]}" if delivery_context else "")
        msg = client.messages.create(**kwargs)
        try:
            BillingUsageService().record_capability(
                "sms", reference=f"twilio:message:{msg.sid}", source="twilio-sms",
                details={"provider": "twilio", "status": str(getattr(msg, "status", "accepted") or "accepted")},
            )
        except Exception:
            pass

        print(f"[SMS] Enviado correctamente (sid={msg.sid})")
        return {"ok": True, "provider_sid": msg.sid, "provider_status": str(getattr(msg, "status", "accepted") or "accepted")}
    except Exception as e:
        print(f"[SMS] Error de proveedor: {type(e).__name__}")
        status = getattr(e, "status", None)
        if delivery_context:
            return {"ok": False, "error": type(e).__name__, "permanent": bool(status and 400 <= status < 500 and status != 429), "uncertain": status is None or status >= 500}
        return {"ok": False, "error": type(e).__name__, "permanent": False}


def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion="", *, observaciones=None):
    """Conserva el SMS breve; observaciones solo se incluyen en WhatsApp."""
    if not Config.SMS_ENABLED:
        print("[TEST/SMS DESACTIVADO] Envío de comprobante omitido.")
        return {"ok": False, "error": "canal_deshabilitado", "permanent": True}

    destino = _normalizar_telefono(telefono)
    if not destino:
        print("[SMS] Teléfono no válido para envío.")
        return {"ok": False, "error": "telefono_no_valido", "permanent": True}

    mensaje = _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion, ubicacion)
    return _enviar(destino, mensaje)


def enviar_cancelacion_async(telefono, nombre=None):
    """Envía la cancelación antes de devolver el control al runtime."""
    if not Config.SMS_ENABLED:
        print("[TEST/SMS DESACTIVADO] Envío de cancelación omitido.")
        return {"ok": False, "error": "canal_deshabilitado", "permanent": True}

    destino = _normalizar_telefono(telefono)
    if not destino:
        print("[SMS] Teléfono no válido para envío.")
        return {"ok": False, "error": "telefono_no_valido", "permanent": True}

    mensaje = _construir_mensaje_cancelada(nombre)
    return _enviar(destino, mensaje)
