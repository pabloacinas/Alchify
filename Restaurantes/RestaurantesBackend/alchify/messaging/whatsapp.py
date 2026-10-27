"""Envío de mensajes de confirmación de reserva vía Twilio WhatsApp (asíncrono)."""
import re
import unicodedata
import json

from alchify.config import Config
from alchify.billing.runtime import BillingUsageService, twilio_status_callback_url
from alchify.restaurant.runtime import get_restaurant_config
from .template_contracts import TEMPLATE_FIELDS, normalize_variables


AYUDA_RESERVA = (
    "¿Necesitas ayuda? Responde a este mensaje para consultar información "
    "del local, modificar o cancelar tu reserva. Nuestro asistente de WhatsApp te guiará."
)


def _observaciones_y_ayuda(observaciones):
    texto = " ".join(str(observaciones or "").split())
    return f"Hemos apuntado: {texto}\n\n{AYUDA_RESERVA}" if texto else AYUDA_RESERVA


def _normalizar_telefono(telefono):
    """Devuelve el número en formato E.164. Asume España (+34) si no hay prefijo.

    Twilio identifica los mensajes entrantes de WhatsApp como
    ``whatsapp:+<numero>``; admitir ese prefijo permite comparar el remitente
    con el teléfono guardado de la reserva y reutilizar esta función para los
    envíos.
    """
    if not telefono:
        return None
    limpio = re.sub(r"^\s*whatsapp:\s*", "", str(telefono), flags=re.IGNORECASE)
    limpio = re.sub(r"[\s\-\(\)]", "", limpio)
    if limpio.startswith("+"):
        return limpio
    if limpio.startswith("00"):
        return "+" + limpio[2:]
    if len(limpio) == 9 and limpio[0] in "6789":
        return Config.WHATSAPP_DEFAULT_COUNTRY_CODE + limpio
    return None


def _quitar_acentos(texto):
    if not texto:
        return ""
    return ''.join(c for c in unicodedata.normalize('NFD', str(texto)) if unicodedata.category(c) != 'Mn')


def _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion, ubicacion, observaciones=None):
    nombre_limpio = _quitar_acentos(nombre)
    message = get_restaurant_config().whatsapp_reservation_template.format(
        nombre=nombre_limpio,
        fecha=fecha,
        hora=hora,
        personas=personas,
        codigo=codigo_confirmacion,
        ubicacion=ubicacion,
    )
    if observaciones or getattr(Config, "WHATSAPP_CHATBOT_ENABLED", False):
        message += "\n\n" + _observaciones_y_ayuda(observaciones)
    return message


def _content_sid_comprobante():
    return getattr(Config, "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT", "")


def _construir_mensaje_cancelada(nombre=None):
    nombre_limpio = _quitar_acentos(nombre)
    restaurante = get_restaurant_config().name
    return (
        f"Hola {nombre_limpio}. Te confirmamos que tu reserva en {restaurante} ha sido "
        "cancelada. Si deseas realizar una nueva reserva, llámanos. Gracias."
    )


def _enviar(numero_destino, mensaje=None, content_sid=None, content_variables=None, *, delivery_context=None):
    if content_sid:
        # Este transporte solo admite los contratos conocidos. No se consulta
        # Twilio en cada envío; la auditoría operativa contrasta el SID remoto.
        settings = [name for name in TEMPLATE_FIELDS if getattr(Config, name, "") == content_sid]
        try:
            if len(settings) != 1:
                raise ValueError("plantilla_desconocida_o_ambigua")
            content_variables = json.dumps(
                normalize_variables(settings[0], json.loads(content_variables)), ensure_ascii=False,
            )
        except (ValueError, TypeError):
            return {"ok": False, "error": "variables_plantilla_invalidas", "permanent": True}

    sid = Config.TWILIO_ACCOUNT_SID
    token = Config.TWILIO_AUTH_TOKEN
    remitente = Config.TWILIO_WHATSAPP_FROM_NUMBER

    if not (sid and token and remitente):
        print("[WhatsApp] Configura TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN y TWILIO_WHATSAPP_FROM_NUMBER en config.py. Envío omitido.")
        return {"ok": False, "error": "canal_no_configurado", "permanent": True}

    try:
        from twilio.rest import Client
    except ImportError:
        print("[WhatsApp] Falta la librería 'twilio'. Instala con: pip install twilio")
        return {"ok": False, "error": "dependencia_twilio_ausente", "permanent": True}

    try:
        if delivery_context:
            from twilio.http.http_client import TwilioHttpClient
            client = Client(sid, token, http_client=TwilioHttpClient(timeout=2))
        else:
            client = Client(sid, token)
        from_whatsapp = remitente if remitente.startswith('whatsapp:') else f"whatsapp:{remitente}"
        to_whatsapp = numero_destino if numero_destino.startswith('whatsapp:') else f"whatsapp:{numero_destino}"
        if content_sid:
            kwargs = dict(
                content_sid=content_sid,
                content_variables=content_variables,
                from_=from_whatsapp,
                to=to_whatsapp
            )
            if callback_url := twilio_status_callback_url():
                kwargs["status_callback"] = callback_url + (f"?pedido_delivery={delivery_context[0]}&pedido_attempt={delivery_context[1]}" if delivery_context else "")
            msg = client.messages.create(**kwargs)
            print(f"[WhatsApp Template] Enviado correctamente (sid={msg.sid}, content_sid={content_sid})")
        else:
            kwargs = {"body": mensaje, "from_": from_whatsapp, "to": to_whatsapp}
            if callback_url := twilio_status_callback_url():
                kwargs["status_callback"] = callback_url + (f"?pedido_delivery={delivery_context[0]}&pedido_attempt={delivery_context[1]}" if delivery_context else "")
            msg = client.messages.create(**kwargs)
            print(f"[WhatsApp] Enviado correctamente (sid={msg.sid})")
        try:
            BillingUsageService().record_capability(
                "whatsapp", reference=f"twilio:message:{msg.sid}", source="twilio-whatsapp",
                details={"provider": "twilio", "status": str(getattr(msg, "status", "accepted") or "accepted")},
            )
        except Exception:
            pass

        return {"ok": True, "provider_sid": msg.sid, "provider_status": str(getattr(msg, "status", "accepted") or "accepted")}
    except Exception as e:
        print(f"[WhatsApp] Error de proveedor: {type(e).__name__}")
        status = getattr(e, "status", None)
        if delivery_context:
            return {"ok": False, "error": type(e).__name__, "permanent": bool(status and 400 <= status < 500 and status != 429), "uncertain": status is None or status >= 500}
        return {"ok": False, "error": type(e).__name__, "permanent": False}


def enviar_comprobante_reserva_async(nombre, fecha, hora, personas, telefono, codigo_confirmacion, ubicacion="", *, observaciones=None):
    """Envía el resguardo antes de devolver el control al runtime."""
    if not Config.WHATSAPP_ENABLED:
        print("[TEST/WhatsApp DESACTIVADO] Envío de comprobante omitido.")
        return {"ok": False, "error": "canal_deshabilitado", "permanent": True}

    destino = _normalizar_telefono(telefono)
    if not destino:
        print("[WhatsApp] Teléfono no válido para envío.")
        return {"ok": False, "error": "telefono_no_valido", "permanent": True}

    content_sid = _content_sid_comprobante()
    remitente = getattr(Config, "TWILIO_WHATSAPP_FROM_NUMBER", "")
    es_sandbox = "4155238886" in str(remitente)

    # En Twilio Sandbox no se soportan Content Templates; en dicho modo enviamos el texto directo
    if content_sid and not es_sandbox:
        nombre_limpio = _quitar_acentos(nombre)
        restaurante = get_restaurant_config().name
        variables = json.dumps({
            "1": str(nombre_limpio),
            "2": restaurante,
            "3": fecha,
            "4": hora,
            "5": str(personas) if personas is not None else None,
            "6": codigo_confirmacion,
            "7": ubicacion,
            "8": " ".join(_observaciones_y_ayuda(observaciones).split()),
        })
        envio = (destino, None, content_sid, variables)
    else:
        envio = (
            destino,
            _construir_comprobante_reserva(nombre, fecha, hora, personas, codigo_confirmacion, ubicacion, observaciones),
        )
    return _enviar(*envio)


def enviar_cancelacion_async(telefono, nombre=None):
    """Envía el resguardo de cancelación antes de devolver el control al runtime."""
    if not Config.WHATSAPP_ENABLED:
        print(f"\n[TEST/WhatsApp DESACTIVADO] Cancelación de reserva enviada\n")
        return {"ok": False, "error": "canal_deshabilitado", "permanent": True}

    destino = _normalizar_telefono(telefono)
    if not destino:
        print("[WhatsApp] Teléfono no válido para envío.")
        return {"ok": False, "error": "telefono_no_valido", "permanent": True}

    content_sid = getattr(Config, "TWILIO_WHATSAPP_CONTENT_SID_CANCELACION", "")
    remitente = getattr(Config, "TWILIO_WHATSAPP_FROM_NUMBER", "")
    es_sandbox = "4155238886" in str(remitente)

    # Fuera del Sandbox, la plantilla aprobada permite enviar la cancelación
    # también cuando no hay una ventana de conversación de 24 horas abierta.
    if content_sid and not es_sandbox:
        variables = json.dumps({
            "1": str(_quitar_acentos(nombre)),
            "2": str(get_restaurant_config().name),
        })
        return _enviar(destino, None, content_sid, variables)

    return _enviar(destino, _construir_mensaje_cancelada(nombre))
