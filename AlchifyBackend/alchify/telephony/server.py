"""Servidor de telefonía (Twilio Voice + Media Streams con Gemini Live).

Permite recibir una llamada telefónica real (a través de un número de Twilio) y
conversar con el asistente configurado en tiempo real mediante Gemini Live.

Arquitectura:
    Móvil → Twilio (número) → POST /voice (TwiML) → WebSocket /media
    → Gemini Live (audio bidireccional en streaming) → Twilio → Móvil

Este servidor se expone a internet con ngrok para la demo:

    uvicorn alchify.telephony.server:app --port 5050
    ngrok http 5050
    # y se configura el webhook de Voz del número de Twilio a https://<ngrok>/voice
"""
import asyncio
import json
import traceback
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from contextlib import asynccontextmanager
from twilio.request_validator import RequestValidator
from sqlalchemy.exc import SQLAlchemyError

BACKEND_ROOT = Path(__file__).resolve().parents[2]

from alchify.config import Config
from alchify.api.errors import register_exception_handlers
from alchify.api.router import api_router
from alchify.api.routers.internal import router as internal_router
from alchify.core.context import cargar_contexto_restaurante
from alchify.llm.client import obtener_cliente
from alchify.messaging.service import enviar_comprobante_reserva_async
from alchify.billing.runtime import BillingUsageService
from alchify.whatsapp_chatbot import WhatsAppChatbotService, create_whatsapp_chatbot_router
from alchify.telephony.history import ConversationAuditService
from alchify.telephony.transfer import construir_twiml_transferencia
from alchify.telephony.diagnostics import emit_diagnostic, safe_text
from alchify.restaurant import get_restaurant_config, initialize_restaurant_config
from datetime import datetime
from zoneinfo import ZoneInfo


# =========================
# Carga el contexto actual de carta y horario desde los PDF del restaurante.
# =========================

CARTA_MD, HORARIO_MD = "", ""

HISTORIAL_LLAMADAS = ConversationAuditService()
STARTUP_ERROR = None


def _log(msg):
    hora_local = datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE)).strftime("%H:%M:%S")
    print(f"[{hora_local}] [restaurant_id={Config.RESTAURANT_ID}] [TELEFONIA SERVER] {msg}", flush=True)


# =========================
# FastAPI: webhook TwiML + WebSocket de audio + WhatsApp reply
# =========================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global CARTA_MD, HORARIO_MD, STARTUP_ERROR
    try:
        Config.validate_runtime()
        _comprobar_base_de_datos()
        initialize_restaurant_config()
        _, HORARIO_MD = cargar_contexto_restaurante()
        CARTA_MD = ""  # Los documentos se actualizan al crear cada instrucción.
        if not hasattr(app.state, "whatsapp_chatbot_service"):
            app.state.whatsapp_chatbot_service = WhatsAppChatbotService() if Config.WHATSAPP_CHATBOT_ENABLED else None
        from alchify.telephony.live_prewarmer import LiveCallManager
        app.state.live_call_manager = LiveCallManager(
            ttl_seconds=Config.LIVE_PREWARM_TTL_SECONDS,
            logger=_log,
        )
        STARTUP_ERROR = None
    except Exception as error:
        STARTUP_ERROR = f"{type(error).__name__}: {error}"
        _log(f"Arranque no preparado: {STARTUP_ERROR}")
    yield
    manager = getattr(app.state, "live_call_manager", None)
    if manager is not None:
        await manager.close()
    from alchify.database.engine import dispose_engine
    from alchify.reservations.providers.factory import close_integrated_provider
    close_integrated_provider()
    dispose_engine()
    _log("Lifespan: engine disposed.")

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(Config.CORS_ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "ngrok-skip-browser-warning"],
)
app.include_router(api_router)
app.include_router(internal_router)
register_exception_handlers(app)


@app.middleware("http")
async def reject_traffic_while_unready(request: Request, call_next):
    if STARTUP_ERROR and request.url.path not in {"/health/live", "/health/ready"}:
        return JSONResponse(status_code=503, content={"detail": "Service not ready"})
    return await call_next(request)


def _comprobar_base_de_datos():
    from alchify.database.engine import SessionLocal
    from sqlalchemy import text

    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL no está configurada.")
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        schema_revision = db.scalar(text("SELECT version_num FROM alembic_version"))
        if schema_revision != Config.EXPECTED_SCHEMA_REVISION:
            raise RuntimeError("La revisión del esquema no es compatible con esta imagen.")
        if Config.ALCHIFY_MODE == "complete":
            pendientes = db.scalar(text(
                "SELECT COUNT(*) FROM reservas "
                "WHERE restaurant_id = :restaurant_id "
                "AND modo_servicio = 'basic' AND estado = 'pendiente'"
            ), {"restaurant_id": Config.RESTAURANT_ID})
            if pendientes:
                raise RuntimeError(
                    "No se puede arrancar en ALCHIFY_MODE=complete mientras existan "
                    "solicitudes basic pendientes. Resuélvelas antes de cambiar de modo."
                )
        if Config.ALCHIFY_MODE == "integrated":
            conflicts = db.scalar(text(
                "SELECT COUNT(*) FROM reservas "
                "WHERE restaurant_id = :restaurant_id AND ("
                "(modo_servicio = 'basic' AND estado = 'pendiente') OR "
                "(estado = 'confirmada' AND inicio >= now()))"
            ), {"restaurant_id": Config.RESTAURANT_ID})
            if conflicts:
                raise RuntimeError(
                    "No se puede activar integrated mientras existan solicitudes basic "
                    "pendientes o reservas locales futuras activas."
                )

@app.get("/health/live")
async def health_live():
    return {"status": "ok"}

@app.get("/health/ready")
async def health_ready():
    try:
        if STARTUP_ERROR:
            raise RuntimeError(STARTUP_ERROR)
        await asyncio.wait_for(asyncio.to_thread(_comprobar_base_de_datos), timeout=3)
        get_restaurant_config()
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database not ready")


def _host_publico(connection) -> str:
    configured = Config.TELEFONIA_PUBLIC_HOST.strip().removeprefix("https://").removeprefix("http://")
    if configured:
        return configured.rstrip("/")
    return connection.headers.get("x-forwarded-host") or connection.url.netloc


def _url_publica_twilio(connection, *, websocket=False) -> str:
    scheme = "wss" if websocket else "https"
    if Config.APP_ENV != "production" and not Config.TELEFONIA_PUBLIC_HOST:
        scheme = connection.url.scheme
    url = f"{scheme}://{_host_publico(connection)}{connection.url.path}"
    if connection.url.query:
        url += f"?{connection.url.query}"
    return url


async def _formulario_twilio_validado(request: Request):
    form = await request.form()
    if not Config.TWILIO_VALIDATE_SIGNATURES:
        return form

    signature = request.headers.get("x-twilio-signature", "")
    validator = RequestValidator(Config.TWILIO_AUTH_TOKEN)
    if not validator.validate(_url_publica_twilio(request), dict(form), signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")
    return form


def _telefono_enmascarado(telefono) -> str:
    raw = str(telefono or "")
    return f"***{raw[-3:]}" if len(raw) >= 3 else "***"


app.include_router(create_whatsapp_chatbot_router(_formulario_twilio_validado))


@app.post("/twilio/message-status", status_code=204)
async def twilio_message_status(request: Request):
    """Callback firmado de Twilio; complementa el registro inmediato del envío."""
    form = await _formulario_twilio_validado(request)
    sid = str(form.get("MessageSid") or form.get("SmsSid") or "").strip()
    if sid:
        destination = str(form.get("To") or "").lower()
        capability = "whatsapp" if destination.startswith("whatsapp:") else "sms"
        status = str(form.get("MessageStatus") or "unknown").lower()
        await asyncio.to_thread(
            BillingUsageService().record_capability,
            capability,
            reference=f"twilio:message:{sid}",
            source=f"twilio-{capability}",
            details={"provider": "twilio", "status": status},
        )
    return Response(status_code=204)



def _twiml_stream(host, telefono, call_sid=None):
    """Devuelve el TwiML que abre el stream de audio y, al desconectarse, pide a
    /voice/post-stream la siguiente acción (colgar o transferir a un camarero).

    Twilio solo obedece el <Redirect> cuando el <Connect><Stream> termina de forma
    controlada (p. ej. cerrando el WebSocket desde nuestro lado); no se puede
    redirigir esta llamada por la API REST mientras el stream sigue conectado.
    """
    wss_url = f"wss://{escape(host)}/media"
    redirect_url = f"https://{escape(host)}/voice/post-stream"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Connect><Stream url=\"{wss_url}\">"
        f"<Parameter name=\"telefono\" value=\"{escape(str(telefono))}\" />"
        f"<Parameter name=\"callSid\" value=\"{escape(str(call_sid or ''))}\" />"
        "</Stream></Connect>"
        f"<Redirect method=\"POST\">{redirect_url}</Redirect>"
        "</Response>"
    )


@app.get("/voice", operation_id="voice_get")
@app.post("/voice", operation_id="voice_post")
async def voice(request: Request):
    """Webhook que Twilio invoca cuando entra una llamada."""
    if request.method == "POST":
        form = await _formulario_twilio_validado(request)
        telefono = form.get("From") or form.get("Caller")
        call_sid = form.get("CallSid")
    else:
        await _formulario_twilio_validado(request)
        telefono = request.query_params.get("From") or request.query_params.get("Caller")
        call_sid = request.query_params.get("CallSid")
    get_restaurant_config()
        
    if not telefono:
        telefono = "desconocido"
    
    host = _host_publico(request)
    if Config.SALUDO_GRABACION and call_sid:
        from .live import ControladorTelefoniaLive
        manager = getattr(request.app.state, "live_call_manager", None)
        if manager is not None:
            started = asyncio.get_running_loop().time()
            _log("[LIVE] SALUDO_GRABACION=true. Preparando saludo con Gemini Live.")
            pending = await manager.prepare(
                str(call_sid),
                lambda: ControladorTelefoniaLive(
                    None, f"pending-{call_sid}", telefono, obtener_cliente(), CARTA_MD, HORARIO_MD,
                    logger=_log, call_sid=str(call_sid), saludo_dinamico=True, esperar_stream=True,
                ),
            )
            await manager.wait_briefly(pending, Config.LIVE_PREWARM_TIMEOUT_SECONDS)
            _log(f"[LATENCIA] /voice -> TwiML: {asyncio.get_running_loop().time() - started:.2f}s")
    elif Config.SALUDO_GRABACION:
        _log("[LIVE] SALUDO_GRABACION=true sin CallSid; se iniciará Gemini al abrir /media.")
    _log(f"Llamada entrante de {_telefono_enmascarado(telefono)}; preparando Media Stream.")
    return PlainTextResponse(_twiml_stream(host, telefono, call_sid), media_type="application/xml")


@app.api_route("/voice/post-stream", methods=["POST"])
async def voice_post_stream(request: Request):
    """Webhook que Twilio invoca justo al desconectarse el <Stream> de audio.

    Decide si la llamada debe colgarse o transferirse a un camarero según el
    estado que el controlador de la llamada dejó guardado en la base de datos
    antes de cerrar el WebSocket (no se puede saber de otra forma, ya que el
    proceso que atendió el audio pudo ejecutarse en otra instancia).
    """
    form = await _formulario_twilio_validado(request)
    get_restaurant_config()
    call_sid = form.get("CallSid")
    host = _host_publico(request)

    estado = await asyncio.to_thread(HISTORIAL_LLAMADAS.obtener_estado_por_call_sid, call_sid) if call_sid else None
    numero_destino = estado.get("transferida_a") if estado else None
    emit_diagnostic("transfer_post_stream_decision", call_sid=call_sid,
                    enabled=Config.TRANSFER_ENABLED, history_found=estado is not None,
                    history_state=estado.get("estado") if estado else None,
                    destination_configured=bool(numero_destino),
                    action="dial" if Config.TRANSFER_ENABLED and estado and estado.get("estado") == "transferida" and numero_destino else "hangup")

    if Config.TRANSFER_ENABLED and estado and estado.get("estado") == "transferida" and numero_destino:
        _log(f"[Transferencia] Cerrado el stream {call_sid}; iniciando transferencia.")
        twiml = construir_twiml_transferencia(
            numero_destino,
            action_url=f"https://{host}/voice/transfer-status",
        )
        return PlainTextResponse(twiml, media_type="application/xml")

    return PlainTextResponse(
        '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
        media_type="application/xml",
    )


@app.api_route("/voice/transfer-status", methods=["POST"])
async def voice_transfer_status(request: Request):
    """Webhook que Twilio invoca tras intentar el <Dial> de transferencia a un camarero."""
    form = await _formulario_twilio_validado(request)
    estado_dial = (form.get("DialCallStatus") or "").lower()
    emit_diagnostic("transfer_dial_result", severity="INFO" if estado_dial == "completed" else "WARNING",
                    call_sid=form.get("CallSid"), dial_call_sid=form.get("DialCallSid"),
                    dial_status=safe_text(estado_dial), error_code=safe_text(form.get("ErrorCode") or ""))
    telefono = form.get("From") or "desconocido"

    if estado_dial == "completed":
        _log(f"[Transferencia] Llamada de {_telefono_enmascarado(telefono)} atendida.")
        return PlainTextResponse(
            '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
            media_type="application/xml",
        )

    _log(f"[Transferencia] Sin respuesta para {_telefono_enmascarado(telefono)} (estado={estado_dial!r}).")
    disculpa = (
        "Lo siento, ahora mismo no hay nadie disponible para atenderte. "
        "Puedes volver a llamar más tarde. Gracias por tu paciencia."
    )
    return PlainTextResponse(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Say language=\"es-ES\">{escape(disculpa)}</Say><Hangup/></Response>",
        media_type="application/xml",
    )


@app.websocket("/media")
async def media(ws: WebSocket):
    if STARTUP_ERROR:
        await ws.close(code=1013, reason="Service not ready")
        return
    """Canal de audio en tiempo real con Twilio (Media Streams y Gemini Live)."""
    if Config.TWILIO_VALIDATE_SIGNATURES:
        signature = ws.headers.get("x-twilio-signature", "")
        validator = RequestValidator(Config.TWILIO_AUTH_TOKEN)
        if not validator.validate(_url_publica_twilio(ws, websocket=True), {}, signature):
            await ws.close(code=1008)
            return
    await ws.accept()

    try:
        from .live import gestionar_media_live
    except ImportError:
        from .live import gestionar_media_live
    try:
        await gestionar_media_live(
            ws,
            obtener_cliente(),
            CARTA_MD,
            HORARIO_MD,
            logger=_log,
            live_call_manager=getattr(app.state, "live_call_manager", None),
        )
    except WebSocketDisconnect:
        _log("WebSocket Live desconectado.")
    except Exception:
        _log("Error en el WebSocket Live:\n" + traceback.format_exc())
    finally:
        try:
            await ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=Config.TELEFONIA_PORT)
