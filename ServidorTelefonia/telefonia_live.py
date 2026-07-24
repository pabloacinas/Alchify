"""Controlador asíncrono de Twilio Media Streams para Gemini Live."""

import asyncio
import base64
import json
import os
import re
import sys
import time
import unicodedata

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from config import Config
from main import crear_system_prompt, procesar_turno
from reservas import GestorReservas
from voice.live.client import crear_configuracion_live, obtener_cliente_live
from voice.live.local_loop import INSTRUCCIONES_PUENTE
from voice.live.orchestrator import LiveTurnOrchestrator, crear_herramienta_procesar_turno
from voice.live.session import GeminiLiveSession

try:
    from .telefonia_audio import LiveToTwilioAudio, TwilioToLiveAudio, trocear_frames
    from .telefonia_logger import close_call_logger, get_call_logger
except ImportError:
    from telefonia_audio import LiveToTwilioAudio, TwilioToLiveAudio, trocear_frames
    from telefonia_logger import close_call_logger, get_call_logger


_FIN = object()
_MARCA_FIN = object()
ACCIONES_TERMINALES = {
    "RESERVA_CONFIRMADA",
    "CANCELACION_CONFIRMADA",
    "MODIFICACION_CONFIRMADA",
    "RESERVA_PENDIENTE_WHATSAPP",
}


class ControladorTelefoniaLive:
    """Mantiene una sesión Gemini Live y el audio bidireccional de una llamada."""

    def __init__(
        self,
        ws,
        stream_sid,
        telefono,
        cliente_texto,
        carta_md,
        horario_md,
        logger=print,
    ):
        self.ws = ws
        self.stream_sid = stream_sid
        self.telefono = telefono
        self.cliente_texto = cliente_texto
        self.carta_md = carta_md
        self.horario_md = horario_md
        self.log = logger
        self.activo = True
        self._inicio_llamada = time.monotonic()
        self._primer_frame_enviado = False
        self._tool_response_at = None

        self._entrada = asyncio.Queue()
        self._salida = asyncio.Queue()
        self._send_lock = asyncio.Lock()
        self._codec_entrada = TwilioToLiveAudio()
        self._codec_salida = LiveToTwilioAudio()
        self._generacion_audio = 0
        self._transcripcion_salida = []
        self._cuelgue_pendiente = False
        self._audio_terminal_iniciado = False
        self._mark_enviado = False
        self._mark_nombre = f"alchi-fin-{stream_sid}"
        self._timeout_cuelgue_task = None

        self.gestor = GestorReservas(llm_client=cliente_texto)
        self.historial = []
        self.orchestrator = LiveTurnOrchestrator(
            cliente_texto,
            carta_md,
            horario_md,
            self.gestor,
            self.historial,
            logger=logger,
            procesador_turno=procesar_turno,
        )
        system_instruction = crear_system_prompt(carta_md, horario_md) + INSTRUCCIONES_PUENTE
        config = crear_configuracion_live(
            system_instruction,
            tools=[crear_herramienta_procesar_turno()],
        )
        self.live = GeminiLiveSession(
            obtener_cliente_live(),
            Config.GEMINI_LIVE_MODEL,
            config,
            orchestrator=self.orchestrator,
            require_tool_before_audio=True,
        )

    def recibir_mulaw(self, datos_mulaw):
        if not self.activo or not datos_mulaw:
            return
        pcm_16k = self._codec_entrada.convertir(datos_mulaw)
        if pcm_16k:
            self._entrada.put_nowait(pcm_16k)

    def detener(self):
        if not self.activo:
            return
        self.activo = False
        self._entrada.put_nowait(_FIN)

    async def _fuente_audio(self):
        while self.activo:
            item = await self._entrada.get()
            if item is _FIN:
                return
            yield item

    async def _enviar_json(self, datos):
        async with self._send_lock:
            await self.ws.send_text(json.dumps(datos))

    def _encolar_frame(self, frame):
        self._salida.put_nowait((self._generacion_audio, frame))

    async def _on_audio(self, pcm_24k):
        if self._tool_response_at is not None:
            latencia = time.monotonic() - self._tool_response_at
            self.log(f"[LATENCIA] LIVE tool response -> primer audio: {latencia:.2f}s")
            self._tool_response_at = None
        if self._cuelgue_pendiente:
            self._audio_terminal_iniciado = True
        for frame in self._codec_salida.convertir(pcm_24k):
            self._encolar_frame(frame)

    async def _on_interrupted(self):
        self._generacion_audio += 1
        self._codec_salida.reset()
        while True:
            try:
                self._salida.get_nowait()
            except asyncio.QueueEmpty:
                break
        await self._enviar_json({
            "event": "clear",
            "streamSid": self.stream_sid,
        })
        self.log(f"[LIVE] Barge-in: audio pendiente descartado ({self.telefono}).")

    def _on_input_transcription(self, texto, final):
        if final and texto.strip():
            self.log(f"[LIVE] Usuario: {texto.strip()!r}")

    def _on_output_transcription(self, texto, final):
        if texto:
            self._transcripcion_salida.append(texto)
        if final:
            self._registrar_transcripcion_salida()

    def _registrar_transcripcion_salida(self):
        if not self._transcripcion_salida:
            return
        texto = "".join(self._transcripcion_salida)
        self._transcripcion_salida.clear()
        texto = re.sub(r"<ctrl\d+>", "", texto).strip()
        if texto:
            self.log(f"[LIVE] Alchi: {texto!r}")

    def _on_tool_response(self, function_call, function_response):
        resultado = function_response.response or {}
        texto = str(resultado.get("texto") or "").strip()
        accion = resultado.get("accion")
        self.log(f"[LIVE] Núcleo ({accion or 'SIN_ACCION'}): {texto!r}")
        self._tool_response_at = time.monotonic()
        if accion in ACCIONES_TERMINALES:
            self._cuelgue_pendiente = True
            self._audio_terminal_iniciado = False

    def _on_turn_complete(self):
        self._registrar_transcripcion_salida()
        if (
            self._cuelgue_pendiente
            and self._audio_terminal_iniciado
            and not self._mark_enviado
        ):
            self._mark_enviado = True
            self._salida.put_nowait((self._generacion_audio, _MARCA_FIN))

    async def _forzar_cuelgue(self):
        await asyncio.sleep(8)
        if self.activo:
            self.log("[LIVE] Timeout esperando mark de Twilio; cerrando llamada.")
            await self._colgar()

    async def _colgar(self):
        if not self.activo:
            return
        self.log(f"[LIVE] Cerrando llamada de {self.telefono}.")
        self.detener()
        try:
            await self.ws.close(code=1000)
        except Exception:
            pass

    async def confirmar_mark(self, nombre):
        if nombre != self._mark_nombre or not self._cuelgue_pendiente:
            return False
        self.log("[LIVE] Twilio confirmó la reproducción del audio final.")
        if self._timeout_cuelgue_task is not None:
            self._timeout_cuelgue_task.cancel()
        await self._colgar()
        return True

    async def _enviar_audio_twilio(self):
        siguiente_frame = time.monotonic()
        while self.activo:
            generacion, frame = await self._salida.get()
            if generacion != self._generacion_audio:
                continue

            if frame is _MARCA_FIN:
                await self._enviar_json({
                    "event": "mark",
                    "streamSid": self.stream_sid,
                    "mark": {"name": self._mark_nombre},
                })
                self._timeout_cuelgue_task = asyncio.create_task(self._forzar_cuelgue())
                continue

            await self._enviar_json({
                "event": "media",
                "streamSid": self.stream_sid,
                "media": {"payload": base64.b64encode(frame).decode("ascii")},
            })
            if not self._primer_frame_enviado:
                self._primer_frame_enviado = True
                latencia = time.monotonic() - self._inicio_llamada
                self.log(f"[LATENCIA] L0 (primer audio a Twilio): {latencia:.2f}s")
            siguiente_frame += 0.02
            espera = siguiente_frame - time.monotonic()
            if espera > 0:
                await asyncio.sleep(espera)
            elif espera < -0.1:
                siguiente_frame = time.monotonic()

    async def ejecutar(self):
        self.log(f"[LIVE] Iniciando sesión para {self.telefono}.")
        sender_task = asyncio.create_task(self._enviar_audio_twilio())
        try:
            async with self.live.conectar() as session:
                send_task = asyncio.create_task(
                    self.live.enviar_audio(
                        session,
                        self._fuente_audio(),
                        Config.LIVE_INPUT_SAMPLE_RATE,
                    )
                )
                receive_task = asyncio.create_task(
                    self.live.recibir(
                        session,
                        on_audio=self._on_audio,
                        on_interrupted=self._on_interrupted,
                        on_input_transcription=self._on_input_transcription,
                        on_output_transcription=self._on_output_transcription,
                        on_turn_complete=self._on_turn_complete,
                        on_tool_response=self._on_tool_response,
                    )
                )
                done, pending = await asyncio.wait(
                    {send_task, receive_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                for task in done:
                    task.result()
        finally:
            self.activo = False
            sender_task.cancel()
            await asyncio.gather(sender_task, return_exceptions=True)
            if self._timeout_cuelgue_task is not None:
                self._timeout_cuelgue_task.cancel()
            self.log(f"[LIVE] Sesión finalizada para {self.telefono}.")


async def gestionar_media_live(
    ws,
    cliente_texto,
    carta_md,
    horario_md,
    logger=print,
):
    """Procesa eventos Twilio y garantiza un único controlador por WebSocket."""
    controlador = None
    controller_task = None
    monitor_task = None
    call_logger = None

    async def vigilar_controlador(task, call_log):
        try:
            await task
        except asyncio.CancelledError:
            return
        except Exception as exc:
            call_log.exception(f"[LIVE] El controlador terminó con error: {exc}")
        finally:
            try:
                await ws.close(code=1000)
            except Exception:
                pass
    try:
        while True:
            try:
                mensaje = await ws.receive_text()
            except RuntimeError:
                if controller_task is not None:
                    break
                raise
            datos = json.loads(mensaje)
            evento = datos.get("event")

            if evento == "start":
                if controlador is not None:
                    if call_logger is not None:
                        call_logger.info("[LIVE] Evento start duplicado ignorado.")
                    else:
                        logger("[LIVE] Evento start duplicado ignorado.")
                    continue
                start = datos.get("start", {})
                stream_sid = start.get("streamSid") or datos.get("streamSid")
                params = start.get("customParameters", {}) or {}
                telefono = params.get("From") or params.get("telefono") or "desconocido"
                sid_seguro = re.sub(r"[^A-Za-z0-9]", "", stream_sid or "")[-8:]
                call_suffix = time.strftime("%Y-%m-%d_%H-%M-%S")
                if sid_seguro:
                    call_suffix = f"{call_suffix}_{sid_seguro}"
                call_logger = get_call_logger(telefono, call_suffix)
                controlador = ControladorTelefoniaLive(
                    ws,
                    stream_sid,
                    telefono,
                    cliente_texto,
                    carta_md,
                    horario_md,
                    logger=call_logger.info,
                )
                controller_task = asyncio.create_task(controlador.ejecutar())
                monitor_task = asyncio.create_task(
                    vigilar_controlador(controller_task, call_logger)
                )
                call_logger.info(
                    f"[LIVE] Stream iniciado (streamSid={stream_sid}) | telefono={telefono}"
                )

            elif evento == "media" and controlador is not None:
                payload = datos.get("media", {}).get("payload")
                if payload:
                    controlador.recibir_mulaw(base64.b64decode(payload))

            elif evento == "stop":
                if call_logger is not None:
                    call_logger.info("[LIVE] Stream detenido por Twilio.")
                else:
                    logger("[LIVE] Stream detenido por Twilio.")
                break

            elif evento == "mark" and controlador is not None:
                nombre = datos.get("mark", {}).get("name")
                if await controlador.confirmar_mark(nombre):
                    break
    finally:
        if controlador is not None:
            controlador.detener()
        if controller_task is not None:
            try:
                await asyncio.wait_for(controller_task, timeout=5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                controller_task.cancel()
                await asyncio.gather(controller_task, return_exceptions=True)
            except Exception:
                pass
        if monitor_task is not None:
            monitor_task.cancel()
            await asyncio.gather(monitor_task, return_exceptions=True)
        if call_logger is not None:
            close_call_logger(call_logger)