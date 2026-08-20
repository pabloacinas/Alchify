"""Transferencia de una llamada en curso a una persona real (Twilio Voice).

Redirige el ``Call`` activo mediante la API REST de Twilio mientras el
``<Stream>`` con Gemini Live sigue conectado; Twilio corta el stream y
ejecuta el nuevo TwiML sobre la misma llamada, sin que el cliente cuelgue.
"""
from xml.sax.saxutils import escape, quoteattr

from alchify.config import Config


def construir_twiml_transferencia(
    numero_destino: str,
    *,
    caller_id: str | None = None,
    timeout: int | None = None,
    anuncio: str | None = None,
    action_url: str | None = None,
) -> str:
    """Devuelve el TwiML que anuncia el traspaso y marca al número del camarero."""

    caller_id = caller_id or Config.TRANSFER_CALLER_ID
    timeout = timeout or Config.TRANSFER_TIMEOUT_SECONDS
    anuncio = anuncio or "Te paso con un compañero del restaurante, un momento."

    dial_attrs = f'answerOnBridge="true" timeout="{int(timeout)}"'
    if caller_id:
        dial_attrs += f" callerId={quoteattr(caller_id)}"
    if action_url:
        dial_attrs += f' action={quoteattr(action_url)} method="POST"'

    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Say language=\"es-ES\">{escape(anuncio)}</Say>"
        f"<Dial {dial_attrs}>"
        f"<Number>{escape(numero_destino)}</Number>"
        "</Dial>"
        "</Response>"
    )


def redirigir_llamada(
    call_sid: str,
    *,
    numero_destino: str | None = None,
    caller_id: str | None = None,
    timeout: int | None = None,
    anuncio: str | None = None,
    action_url: str | None = None,
) -> bool:
    """Redirige una llamada activa de Twilio a ``numero_destino``.

    Se ejecuta de forma síncrona (bloqueante); llamar siempre desde
    ``asyncio.to_thread`` para no bloquear el bucle de audio.
    """

    numero_destino = numero_destino or Config.TRANSFER_PHONE_NUMBER
    sid = Config.TWILIO_ACCOUNT_SID
    token = Config.TWILIO_AUTH_TOKEN

    if not (call_sid and numero_destino and sid and token):
        print("[Transferencia] Faltan datos (call_sid, número destino o credenciales Twilio). Transferencia omitida.")
        return False

    try:
        from twilio.rest import Client
    except ImportError:
        print("[Transferencia] Falta la librería 'twilio'. Instala con: pip install twilio")
        return False

    twiml = construir_twiml_transferencia(
        numero_destino,
        caller_id=caller_id,
        timeout=timeout,
        anuncio=anuncio,
        action_url=action_url,
    )

    try:
        client = Client(sid, token)
        client.calls(call_sid).update(twiml=twiml)
        print(f"[Transferencia] Llamada {call_sid} redirigida a {numero_destino}.")
        return True
    except Exception as error:
        print(f"[Transferencia] Error al redirigir la llamada {call_sid}: {error}")
        return False
