"""Servidor de telefonía para Alchi (Twilio Voice + Media Streams).

Permite recibir una llamada telefónica real (a través de un número de Twilio) y
conversar con el asistente Alchi por voz, reutilizando el mismo cerebro que la
centralita web: `procesar_turno`, `GestorReservas` y el STT/TTS de Google Cloud.

Arquitectura:
    Móvil → Twilio (número) → POST /voice (TwiML) → WebSocket /media
    → STT (mu-law 8 kHz) → procesar_turno → TTS (mu-law 8 kHz) → Twilio → Móvil

Este servidor es independiente de `server.py` (el panel web sigue intacto). Se
expone a internet con ngrok para la demo:

    uvicorn telefonia_server:app --port 5050
    ngrok http 5050
    # y se configura el webhook de Voz del número de Twilio a https://<ngrok>/voice
"""
import asyncio
import base64
import json
import os
import queue
import sys
import threading
import time
import traceback

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from config import Config
from llm_provider import obtener_cliente
from db_manager import DBManager
from main import crear_system_prompt
from reservas import GestorReservas
from message.mensajeria import enviar_confirmacion_final_async, enviar_cancelacion_async
from message.whatsapp import _enviar as whatsapp_enviar_directo, _normalizar_telefono as whatsapp_normalizar
import unicodedata
from datetime import datetime
try:
    from .telefonia import LlamadaTelefonica
    from .telefonia_audio import TwilioInboundStream, trocear_frames
except Exception:
    from telefonia import LlamadaTelefonica
    from telefonia_audio import TwilioInboundStream, trocear_frames


# =========================
# Carga de contexto (carta + horario) una sola vez al arrancar
# =========================

def _cargar_md(ruta_cache):
    if os.path.exists(ruta_cache):
        with open(ruta_cache, "r", encoding="utf-8") as f:
            return f.read()
    return ""


_BASE = PROJECT_ROOT
CLIENTE = obtener_cliente()
CARTA_MD = _cargar_md(os.path.join(_BASE, Config.ARCHIVO_CARTA_MD))
HORARIO_MD = _cargar_md(os.path.join(_BASE, Config.ARCHIVO_HORARIO_MD))


# Instancia de DBManager para el webhook de WhatsApp
_db_path = os.path.join(NUCLEO_PATH, Config.DB_SQLITE_PATH)
_schema_path = os.path.join(NUCLEO_PATH, Config.SCHEMA_SQL_PATH)
DB_WHATSAPP = DBManager(_db_path, _schema_path)


def _log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] [TELEFONIA SERVER] {msg}", flush=True)


# Pre-calentar LLM y cachear saludo al arrancar
def _precalentar_llm():
    """Prepara el prefijo real de carta y horario usado en conversación."""
    try:
        from llm_chat import generar_respuesta_stream
        _log("Pre-calentando LLM (streaming)...")
        for _ in generar_respuesta_stream(
            CLIENTE,
            [
                {"role": "system", "content": crear_system_prompt(CARTA_MD, HORARIO_MD)},
                {"role": "user", "content": "¿Qué ofertas tenéis?"},
            ],
            model=Config.GEMINI_MODEL,
            temperature=0,
            max_tokens=40,
        ):
            pass
        _log("LLM (streaming) pre-calentado.")
    except Exception as e:
        _log(f"Error pre-calentando LLM (streaming): {e}")


def _precalentar_llm_extractor():
    """Prepara el prompt estructurado real usado por el extractor de reservas."""
    try:
        _log("Pre-calentando LLM (extractor, no-streaming)...")
        gestor = GestorReservas(llm_client=CLIENTE)
        gestor._extraer_datos_con_llm(
            "Quiero reservar mañana a las 21:00 para 4 personas, "
            "a nombre de Prueba, teléfono 600000000",
            "INACTIVO",
        )
        _log("LLM (extractor) pre-calentado.")
    except Exception as e:
        _log(f"Error pre-calentando LLM (extractor): {e}")


def _precalentar_tts_streaming():
    """Pre-calienta la sesión gRPC de streaming_synthesize del TTS.

    sintetizar_streaming_telefonia usa streaming_synthesize, que abre su
    propia sesión gRPC independiente de synthesize_speech. Sin pre-calentamiento
    la primera respuesta real tardó ~2-3s extra.
    """
    try:
        from voice.tts import _get_cliente as _get_tts_cliente, _audio_config_streaming, _voz_streaming
        import queue
        from google.cloud import texttospeech as tts
        _log("Pre-calentando TTS streaming...")
        cliente_tts = _get_tts_cliente()
        config = tts.StreamingSynthesizeConfig(
            voice=_voz_streaming(),
            streaming_audio_config=_audio_config_streaming(),
        )
        config_req = tts.StreamingSynthesizeRequest(streaming_config=config)
        def _reqs():
            yield config_req
            yield tts.StreamingSynthesizeRequest(
                input=tts.StreamingSynthesisInput(text="Hola")
            )
        for _ in cliente_tts.streaming_synthesize(requests=_reqs()):
            break  # Solo necesitamos que la sesión gRPC arranque
        _log("TTS streaming pre-calentado.")
    except Exception as e:
        _log(f"Error pre-calentando TTS streaming: {e}")


def _pregenerar_saludo():
    """Pre-genera el audio mu-law del saludo para enviarlo instantáneamente."""
    from voice.tts import sintetizar_telefonia
    try:
        _log("Pre-generando audio del saludo...")
        audio = sintetizar_telefonia(Config.VOZ_SALUDO_INICIAL)
        _log(f"Saludo pre-generado ({len(audio)} bytes mu-law).")
        return audio
    except Exception as e:
        _log(f"Error pre-generando saludo: {e}")
        return None


if Config.VOICE_BACKEND == "legacy":
    _precalentar_llm()
    _precalentar_llm_extractor()
    _precalentar_tts_streaming()
    SALUDO_MULAW = _pregenerar_saludo()
else:
    SALUDO_MULAW = None


# La lógica de la llamada se ha movido a telefonia.py


# =========================
# FastAPI: webhook TwiML + WebSocket de audio + WhatsApp reply
# =========================

app = FastAPI()


def _normalizar_texto(texto):
    """Normaliza texto eliminando acentos y pasando a mayúsculas."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize('NFD', texto.strip())
    sin_acentos = ''.join(c for c in nfkd if unicodedata.category(c) != 'Mn')
    return sin_acentos.upper()


@app.api_route("/whatsapp/reply", methods=["GET", "POST"])
async def whatsapp_reply(request: Request):
    """Webhook que Twilio invoca cuando el usuario responde al WhatsApp de reserva.
    
    Procesa respuestas CONFIRMAR / CANCELAR para gestionar reservas pendientes.
    Configurar en Twilio: Messaging > WhatsApp Sandbox > "When a message comes in" → https://<ngrok>/whatsapp/reply
    """
    form = await request.form()
    numero_raw = form.get("From", "")           # ej: "whatsapp:+34612345678"
    body = (form.get("Body") or "").strip()
    respuesta_texto = _normalizar_texto(body)    # ej: "CONFIRMAR", "CANCELAR"
    
    _log(f"[WhatsApp Reply] De: {numero_raw} | Texto: {body!r} | Normalizado: {respuesta_texto}")

    # Buscar reserva pendiente por teléfono
    reserva = DB_WHATSAPP.obtener_reserva_pendiente_por_telefono(numero_raw)
    
    # Extraer número destino para respuestas
    destino = numero_raw  # ya viene en formato "whatsapp:+34..."
    
    if respuesta_texto == "CONFIRMAR":
        if not reserva:
            _log("[WhatsApp Reply] No hay reserva pendiente para este número.")
            whatsapp_enviar_directo(destino, "No tienes ninguna reserva pendiente de confirmar.")
            return PlainTextResponse("")
        
        resultado = DB_WHATSAPP.confirmar_reserva_pendiente(reserva["codigo_confirmacion"])
        
        if resultado.get("ok"):
            fecha_mostrar = datetime.strptime(resultado["fecha"], "%Y-%m-%d").strftime("%d/%m/%Y")
            _log(f"[WhatsApp Reply] Reserva confirmada: {resultado['nombre']} el {fecha_mostrar}")
            enviar_confirmacion_final_async(
                nombre=resultado["nombre"],
                fecha=fecha_mostrar,
                hora=resultado["hora"],
                personas=resultado["personas"],
                telefono=resultado["telefono"],
                codigo_confirmacion=reserva["codigo_confirmacion"],
            )
        else:
            reason = resultado.get("reason", "error")
            if reason == "sin_disponibilidad":
                whatsapp_enviar_directo(destino,
                    "Lo sentimos, justo ahora ya no queda disponibilidad para esa hora. "
                    "Llámanos para buscar una alternativa. ¡Disculpa las molestias!"
                )
            else:
                whatsapp_enviar_directo(destino,
                    "Ha ocurrido un error al confirmar tu reserva. "
                    "Por favor, llámanos para solucionarlo."
                )
            _log(f"[WhatsApp Reply] Error al confirmar: {reason}")
    
    elif respuesta_texto == "CANCELAR":
        if not reserva:
            _log("[WhatsApp Reply] No hay reserva pendiente para cancelar.")
            whatsapp_enviar_directo(destino, "No tienes ninguna reserva pendiente de confirmar.")
            return PlainTextResponse("")
        
        exito = DB_WHATSAPP.cancelar_reserva(reserva["id"])
        if exito:
            _log(f"[WhatsApp Reply] Reserva cancelada: {reserva['nombre']}")
            enviar_cancelacion_async(reserva["telefono"])
        else:
            whatsapp_enviar_directo(destino,
                "Ha ocurrido un error al cancelar tu reserva. Llámanos para solucionarlo."
            )
            _log("[WhatsApp Reply] Error al cancelar reserva.")
    
    else:
        _log(f"[WhatsApp Reply] Texto no reconocido: {body!r}")
        whatsapp_enviar_directo(destino,
            "No he entendido tu respuesta. Responde CONFIRMAR o CANCELAR."
        )
    
    return PlainTextResponse("")


def _twiml_stream(host, telefono):
    """Devuelve el TwiML que ordena a Twilio abrir el stream de audio bidireccional."""
    wss_url = f"wss://{host}/media"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Connect><Stream url=\"{wss_url}\">"
        f"<Parameter name=\"telefono\" value=\"{telefono}\" />"
        "</Stream></Connect>"
        "</Response>"
    )


@app.api_route("/voice", methods=["GET", "POST"])
async def voice(request: Request):
    """Webhook que Twilio invoca cuando entra una llamada."""
    if request.method == "POST":
        form = await request.form()
        telefono = form.get("From") or form.get("Caller")
    else:
        telefono = request.query_params.get("From") or request.query_params.get("Caller")
        
    if not telefono:
        telefono = "desconocido"
    
    host = Config.TELEFONIA_PUBLIC_HOST or request.url.hostname
    _log(f"Llamada entrante de {telefono}; respondiendo TwiML con stream a wss://{host}/media")
    return PlainTextResponse(_twiml_stream(host, telefono), media_type="application/xml")


@app.websocket("/media")
async def media(ws: WebSocket):
    """Canal de audio en tiempo real con Twilio (Media Streams)."""
    await ws.accept()

    if Config.VOICE_BACKEND == "gemini_live":
        try:
            from .telefonia_live import gestionar_media_live
        except ImportError:
            from telefonia_live import gestionar_media_live
        try:
            await gestionar_media_live(
                ws,
                CLIENTE,
                CARTA_MD,
                HORARIO_MD,
                logger=_log,
                saludo_cache=None,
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
        return

    loop = asyncio.get_event_loop()

    inbound = TwilioInboundStream()
    outbound = queue.Queue()
    stream_sid = None
    llamada = None

    async def enviar_audio():
        """Lee frames mu-law de `outbound` y los envía a Twilio con pacing exacto."""
        next_frame_time = time.time()
        while True:
            try:
                frame = await loop.run_in_executor(None, outbound.get, True, 0.2)
            except Exception:
                # Timeout de la cola: comprobamos si la llamada sigue viva.
                if llamada is not None and not llamada.activo:
                    _log("Hilo de llamada finalizado, cerrando WebSocket para colgar.")
                    try:
                        await ws.close()
                    except Exception:
                        pass
                    return
                # Si la cola está vacía, reseteamos el reloj para no acumular deuda de tiempo
                next_frame_time = time.time()
                continue
                
            if stream_sid is None:
                next_frame_time = time.time()
                continue
                
            payload = base64.b64encode(frame).decode("ascii")
            await ws.send_text(json.dumps({
                "event": "media",
                "streamSid": stream_sid,
                "media": {"payload": payload},
            }))
            
            # Pacing preciso: calcular cuánto dormir para el siguiente frame (20ms exactos)
            next_frame_time += 0.02
            now = time.time()
            sleep_time = next_frame_time - now
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            else:
                # Si vamos con retraso, avanzamos el reloj al presente para evitar ráfagas masivas
                if sleep_time < -0.1:
                    next_frame_time = now

    sender_task = asyncio.create_task(enviar_audio())

    try:
        while True:
            mensaje = await ws.receive_text()
            datos = json.loads(mensaje)
            evento = datos.get("event")

            if evento == "start":
                start = datos.get("start", {})
                stream_sid = start.get("streamSid") or datos.get("streamSid")
                params = start.get("customParameters", {}) or {}
                telefono = params.get("From") or params.get("telefono") or "desconocido"
                
                call_suffix = time.strftime('%Y-%m-%d_%H-%M-%S')
                _log(f"Stream iniciado (streamSid={stream_sid}) | telefono={telefono}")
                
                llamada = LlamadaTelefonica(telefono, inbound, outbound, CARTA_MD, HORARIO_MD, call_suffix=call_suffix, saludo_cache=SALUDO_MULAW)
                
                llamada.start()

            elif evento == "media":
                payload = datos.get("media", {}).get("payload")
                if payload:
                    inbound.put(base64.b64decode(payload))

            elif evento == "stop":
                _log("Stream detenido por Twilio.")
                break

    except WebSocketDisconnect:
        _log("WebSocket desconectado.")
    except RuntimeError as e:
        if "is not connected" in str(e):
            _log("WebSocket cerrado localmente.")
        else:
            _log("Error en el WebSocket:\n" + traceback.format_exc())
    except Exception:
        _log("Error en el WebSocket:\n" + traceback.format_exc())
    finally:
        if llamada is not None:
            llamada.colgar()
        else:
            inbound.close()
        sender_task.cancel()
        try:
            await ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=Config.TELEFONIA_PORT)
