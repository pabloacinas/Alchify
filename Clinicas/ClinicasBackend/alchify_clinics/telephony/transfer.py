"""Transferencia de una llamada en curso a una persona real (Twilio Voice).

Twilio no permite modificar por API REST una llamada mientras sigue conectada
a un ``<Connect><Stream>``: solo retoma el TwiML de ``/voice`` cuando ese
stream se desconecta de forma controlada (cerrando el WebSocket). Por eso el
webhook ``/voice/post-stream`` -y no este módulo- es quien decide el
siguiente TwiML; aquí solo se construye el ``<Dial>`` hacia el recepcion.
"""
from xml.sax.saxutils import escape, quoteattr

from alchify_clinics.config import Config


def construir_twiml_transferencia(
    numero_destino: str,
    *,
    caller_id: str | None = None,
    timeout: int | None = None,
    anuncio: str | None = None,
    action_url: str | None = None,
) -> str:
    """Devuelve el TwiML que marca al número del recepcion.

    Sin ``anuncio`` no se añade ningún ``<Say>``: el asistente ya se despide con su
    propia voz antes de que el stream se desconecte, y añadir aquí un aviso
    con la voz de Twilio produciría un mensaje duplicado con otra voz.
    """

    caller_id = caller_id or Config.TRANSFER_CALLER_ID
    timeout = timeout or Config.TRANSFER_TIMEOUT_SECONDS

    dial_attrs = f'answerOnBridge="true" timeout="{int(timeout)}"'
    if caller_id:
        dial_attrs += f" callerId={quoteattr(caller_id)}"
    if action_url:
        dial_attrs += f' action={quoteattr(action_url)} method="POST"'

    say_tag = f'<Say language="es-ES">{escape(anuncio)}</Say>' if anuncio else ""

    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"{say_tag}"
        f"<Dial {dial_attrs}>"
        f"<Number>{escape(numero_destino)}</Number>"
        "</Dial>"
        "</Response>"
    )
