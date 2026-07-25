"""Servidor de telefonía para Alchi (Twilio Voice + Media Streams con Gemini Live).

Permite recibir una llamada telefónica real (a través de un número de Twilio) y
conversar con el asistente Alchi en tiempo real mediante Gemini Live.

Arquitectura:
    Móvil → Twilio (número) → POST /voice (TwiML) → WebSocket /media
    → Gemini Live (audio bidireccional en streaming) → Twilio → Móvil

Este servidor se expone a internet con ngrok para la demo:

    uvicorn telefonia_server:app --port 5050
    ngrok http 5050
    # y se configura el webhook de Voz del número de Twilio a https://<ngrok>/voice
"""
import asyncio
import json
import os
import sys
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
from message.mensajeria import enviar_confirmacion_final_async, enviar_cancelacion_async
from message.whatsapp import _enviar as whatsapp_enviar_directo, _normalizar_telefono as whatsapp_normalizar
import unicodedata
from datetime import datetime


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
    """Canal de audio en tiempo real con Twilio (Media Streams y Gemini Live)."""
    await ws.accept()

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
