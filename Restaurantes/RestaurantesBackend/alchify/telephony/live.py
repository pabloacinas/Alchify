"""Controlador asíncrono de Twilio Media Streams para Gemini Live."""

import asyncio
import base64
import json
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from alchify.config import Config
from alchify.voice.live.client import (
    crear_configuracion_live,
    obtener_cliente_live,
    obtener_metadatos_economia_live,
)
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.response_wait import LiveResponseTimeout, ResponseWaitBudget
from alchify.core.prompts import build_live_system_instruction
from alchify.voice.live.reservations import LiveReservationContext
from alchify.voice.live.session import (
    AUDIO_STREAM_END,
    AUDIO_STREAM_START,
    GeminiLiveSession,
)
from alchify.voice.live.tools import obtener_herramientas_live
from alchify.voice.live.tooling import TERMINAL_RESERVATION_TOOLS
from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import opening_status_context

from .audio import (
    LiveToTwilioAudio,
    TwilioToLiveAudio,
    cargar_saludo_mulaw,
    cargar_aviso_error_mulaw,
    es_silencio_mulaw,
    trocear_frames,
)
from .history import CallHistoryMetrics, ConversationAuditService
from .live_state import AudioTurnState
from alchify.economics.service import (
    CallEconomicsRecorder,
    runtime_call_tracker,
    runtime_snapshot,
    stable_connection_id,
)
from .logger import close_call_logger, get_call_logger, obtener_log_crudo
from .diagnostics import emit_diagnostic, error_details, safe_text


_FIN = object()
_MARCA_FIN = object()
_MARCA_REANUDAR_ESCUCHA = object()
_CODIGOS_CIERRE_LIVE_RECUPERABLES = {1006, 1011, 1012, 1013, 1014}


_MAX_RECONEXIONES_LIVE = 1
_ESPERA_RECONEXION_LIVE_S = 0.25


def _detalle_cierre_live(error):
    """Extrae código y motivo de errores WebSocket sin depender del SDK."""
    recibida = getattr(error, "rcvd", None)
    enviada = getattr(error, "sent", None)
    codigo = getattr(recibida, "code", None) or getattr(enviada, "code", None)
    motivo = getattr(recibida, "reason", None) or getattr(enviada, "reason", None)

    if codigo is None:
        codigo = getattr(error, "code", None)
    if motivo is None:
        motivo = getattr(error, "reason", None)

    if codigo is None:
        coincidencia = re.match(r"\s*(\d{4})\b", str(error))
        if coincidencia:
            codigo = int(coincidencia.group(1))
    try:
        codigo = int(codigo) if codigo is not None else None
    except (TypeError, ValueError):
        codigo = None
    return codigo, str(motivo or "").strip() or None


def _es_cierre_live_recuperable(error):
    codigo, _ = _detalle_cierre_live(error)
    return codigo in _CODIGOS_CIERRE_LIVE_RECUPERABLES


class ControladorTelefoniaLive:
    """Controlador que puentea el audio en streaming entre Twilio Voice y Gemini Live."""

    def __init__(
        self,
        ws,
        stream_sid,
        telefono,
        cliente_texto,
        carta_md,
        horario_md,
        logger=print,
        historial: ConversationAuditService | None = None,
        llamada_id: int | None = None,
        call_sid: str | None = None,
        saludo_dinamico: bool | None = None,
        esperar_stream: bool = False,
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
        self.historial = historial
        self.llamada_id = llamada_id
        self.call_sid = call_sid
        self._diagnostic_events = []
        self._audio_counts = {}
        self._live_phase = "initializing"
        self._economics_recorder: CallEconomicsRecorder | None = None
        self._runtime_tracking_registered = False
        self._runtime_allocation = None
        self._economics_session_index = 0
        self._saludo_dinamico = Config.SALUDO_GRABACION if saludo_dinamico is None else saludo_dinamico
        self._stream_adjuntado = asyncio.Event()
        if not esperar_stream:
            self._stream_adjuntado.set()
        self.prewarm_ready_event = asyncio.Event()
        self._primer_audio_gemini_event = asyncio.Event()
        self._prewarm_iniciado_en = time.monotonic()
        self._stream_adjuntado_en = None
        self._turno_iniciado_en = None
        self._latencias_turno_s = []
        self._latencia_saludo_inicial_s = None
        self._historial_estado = "en_curso"
        self._historial_finalizado = False
        self._cierre_confirmado = False
        self._finalizada_en = None
        self._log_conversacion = []
        # Acción a ejecutar cuando termine la despedida: None (aún sin decidir),
        # "colgar" o "transferir" a una persona real.
        self._accion_final = None
        self._transferida_a = None
        self.restaurant = get_restaurant_config()
        self._transfer_phone = Config.TRANSFER_PHONE_NUMBER

        self._entrada = asyncio.Queue()
        self._salida = asyncio.Queue()
        self._send_lock = asyncio.Lock()
        self._codec_entrada = TwilioToLiveAudio()
        self._codec_salida = LiveToTwilioAudio()
        self._generacion_audio = 0
        self._transcripcion_salida = []
        self._cuelgue_pendiente = False
        self._esperando_despedida = False
        self._audio_terminal_iniciado = False
        self._silencio_final_pendiente = []
        self._frames_audio_final_enviados = 0
        self._saludo_completado = False
        self._cliente_ha_hablado = False
        # La entrada de Twilio nunca se acumula mientras el asistente habla.
        # Se habilita únicamente tras recibir el ``mark`` que confirma que el
        # último audio enviado ya se ha reproducido al cliente.
        self._escuchando_usuario = False
        self._estado_audio = AudioTurnState.PROCESSING
        self._frames_cliente_descartados = 0
        self._descarte_cliente_iniciado_en = None
        self._descarte_cliente_iniciado_utc = None
        self._descarte_cliente_ultimo_en = None
        self._descarte_cliente_ultimo_utc = None
        self._turno_audio_emitido = False
        self._contador_marcas_escucha = 0
        self._marca_escucha_pendiente = None
        self._mark_enviado = False
        self._mark_nombre = f"assistant-fin-{stream_sid}"
        self._marca_final_enviada_en = None
        self._timeout_cuelgue_task = None
        self._timeout_respuesta_task = None
        self._timeout_audio_incomprensible_task = None
        self._timeout_intervencion_task = None
        self._turno_escucha = 0
        self._voz_detectada_en_turno = False
        self._texto_detectado_en_turno = False
        self._frames_audio_activo_consecutivos = 0
        self._frames_silencio_consecutivos = 0
        self._esperando_transcripcion_final = False
        self._ignorar_transcripciones_hasta_nueva_voz = False
        self._live_session = None
        self._response_wait = ResponseWaitBudget()

        # Normalizar el teléfono del llamante: quitar prefijo +34 y dejar solo 9 dígitos si es posible
        _tel_raw = str(telefono or "").strip()
        _tel_limpio = _tel_raw.replace("+34", "").replace("+", "").replace(" ", "").replace("-", "")
        _telefono_llamante = _tel_limpio if (_tel_limpio.isdigit() and len(_tel_limpio) >= 9) else None
        # Gemini Live tiene su propio flujo estructurado; no debe arrastrar la
        # máquina de estados textual de GestorReservas.
        self.reservations = LiveReservationContext()
        self.gestor = self.reservations  # alias temporal para handlers compatibles
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor,
            logger=logger,
            telefono_llamante=_telefono_llamante,
        )
        if llamada_id is not None:
            # El repositorio ya existe aquí, por lo que los mensajes generados
            # por herramientas quedan vinculados al id de la llamada.
            self._configurar_economia(llamada_id, call_sid)
        elif esperar_stream:
            # El prewarm puede generar el saludo y su usage_metadata antes de
            # que Twilio abra /media. No perder ese consumo: se vincula al id
            # de llamada real desde ``_configurar_economia`` al recibir start.
            economics_service, economics_region = obtener_metadatos_economia_live()
            self._economics_recorder = CallEconomicsRecorder(
                call_id=None,
                restaurant_id=Config.RESTAURANT_ID,
                model=Config.GEMINI_LIVE_MODEL,
                region=economics_region,
                service=economics_service,
            )
        
        opening_context = opening_status_context()
        system_instruction = build_live_system_instruction(
            carta_md=carta_md,
            horario_md=horario_md,
            restaurant=self.restaurant,
            caller_phone=_telefono_llamante,
            dynamic_greeting=self._saludo_dinamico,
            opening_context=opening_context,
        )
        
        config = crear_configuracion_live(
            system_instruction,
            tools=obtener_herramientas_live(),
        )
        self.live = GeminiLiveSession(
            obtener_cliente_live(),
            Config.GEMINI_LIVE_MODEL,
            config,
            orchestrator=self.orchestrator,
            require_tool_before_audio=False,
            output_correction=self._correccion_salida_insegura,
            input_context=opening_status_context,
            initial_input_context=opening_context,
            event_callback=self._on_live_event,
        )

    async def _on_live_event(self, event, **fields):
        if event == 'tool_execution_started':
            self._response_wait.pause()
        elif event == 'tool_execution_finished':
            self._response_wait.resume()
        elif event == 'tool_send_finished':
            self._tool_response_at = time.monotonic()
        self._diagnosticar(event, **fields)

    def _limpiar_transporte_live(self):
        self._bloquear_escucha_usuario()
        self._esperando_transcripcion_final = False
        self._generacion_audio += 1
        while not self._salida.empty():
            self._salida.get_nowait()
        self._codec_salida.reset()
        self._transcripcion_salida.clear()
        self._marca_escucha_pendiente = None
        self._turno_audio_emitido = False

    async def _avisar_fallo_conexion(self):
        self._response_wait.cancel()
        self._limpiar_transporte_live()
        self._accion_final = 'error'
        self._estado_audio = AudioTurnState.PLAYING
        self._cuelgue_pendiente = True
        self._esperando_despedida = False
        self._clasificar_historial_pendiente('error')
        frames = cargar_aviso_error_mulaw()
        self._diagnosticar('live_recovery_exhausted', severity='ERROR')
        for frame in frames:
            self._encolar_frame(frame)
        self._enviar_mark_cuelgue()
        # El receptor Twilio sigue atendiendo el mark mientras termina este aviso.
        try:
            async with asyncio.timeout(len(frames) * .02 + 2):
                while self.activo and not self._cierre_confirmado:
                    await asyncio.sleep(.05)
        except TimeoutError:
            if self.activo:
                await self._colgar()

    def _contar_audio(self, name, count=1):
        counts = getattr(self, "_audio_counts", None)
        if counts is None:
            self._audio_counts = counts = {}
        counts[name] = counts.get(name, 0) + count

    def _diagnosticar(self, event, *, severity="INFO", **fields):
        encoded = emit_diagnostic(
            event, severity=severity, call_sid=self.call_sid, stream_sid=self.stream_sid,
            call_id=self.llamada_id, provider=Config.GEMINI_LIVE_PROVIDER,
            model=Config.GEMINI_LIVE_MODEL,
            region=Config.GEMINI_LIVE_LOCATION if Config.GEMINI_LIVE_PROVIDER == "vertex" else "global",
            project=Config.GCP_PROJECT_ID if Config.GEMINI_LIVE_PROVIDER == "vertex" else None,
            session_index=getattr(self, "_economics_session_index", 0),
            phase=getattr(self, "_live_phase", "initializing"),
            elapsed_ms=round((time.monotonic() - self._inicio_llamada) * 1000),
            audio_state=str(self._estado_audio), listening=self._escuchando_usuario,
            greeting_completed=self._saludo_completado, client_transcribed=getattr(self, "_cliente_ha_hablado", False),
            turn=self._turno_escucha, audio_counts=dict(getattr(self, "_audio_counts", {})),
            input_queue=self._entrada.qsize(), output_queue=self._salida.qsize(), **fields,
        )
        if self.llamada_id is None:
            events = getattr(self, "_diagnostic_events", [])
            events.append(encoded)
            self._diagnostic_events = events[-100:]
        self.log("[LIVE][DIAG] " + encoded)

    def conservar_diagnostico_prewarm(self, logger, llamada_id):
        """Copia también los fallos anteriores a /media al historial real."""
        for encoded in getattr(self, "_diagnostic_events", []):
            event = json.loads(encoded)
            event["call_id"] = llamada_id
            event["prewarm"] = True
            logger("[LIVE][DIAG] " + json.dumps(event, ensure_ascii=False))
        self._diagnostic_events = []

    async def _tarea_live_diagnosticada(self, coroutine, phase):
        try:
            return await coroutine
        except Exception as error:
            self._diagnosticar("live_task_failed", severity="ERROR", task_phase=phase, error=error_details(error))
            raise

    def _correccion_salida_insegura(self, texto: str) -> str | None:
        """Bloquea únicamente una bienvenida repetida tras el saludo inicial.

        Las horas técnicas no se regeneran aquí: en streaming, el audio puede
        haber empezado a llegar a Twilio antes de que aparezca la transcripción
        ``HH:MM`` y una regeneración provocaría una frase cortada y repetida.
        El formato hablado se fuerza mediante el prompt y los payloads públicos
        de las herramientas Live.
        """
        inicio = re.sub(r"[^a-záéíóúüñ]+", " ", str(texto).casefold()).strip()
        if self._cliente_ha_hablado and re.match(
            r"^(?:hola|buenas|bienvenido|encantad[oa]|qué tal)", inicio
        ):
            return (
                "El cliente ya ha recibido el saludo inicial. No vuelvas a saludar; "
                "responde directamente a su última petición con una frase breve."
            )
        return None

    def adjuntar_stream(self, ws, stream_sid, telefono=None):
        """Entrega a Twilio la misma sesión Live preparada durante el ringing."""
        self.ws = ws
        self.stream_sid = stream_sid
        if telefono:
            self.telefono = telefono
            # La sesión puede haberse precalentado antes de que Twilio aporte
            # ``From``. El orquestador es la fuente de verdad para reservar.
            self.orchestrator.actualizar_telefono_llamante(telefono)
        self._mark_nombre = f"assistant-fin-{stream_sid}"
        self._stream_adjuntado_en = time.monotonic()
        self._stream_adjuntado.set()
        self._diagnosticar("twilio_stream_attached")

    def _configurar_economia(self, llamada_id: int, call_sid: str | None = None) -> None:
        """Activa la captura económica una vez existe la fila de llamada."""
        self.llamada_id = int(llamada_id)
        if call_sid:
            self.call_sid = call_sid
        recorder = self._economics_recorder
        if recorder is None:
            economics_service, economics_region = obtener_metadatos_economia_live()
            recorder = CallEconomicsRecorder(
                call_id=self.llamada_id,
                restaurant_id=Config.RESTAURANT_ID,
                model=Config.GEMINI_LIVE_MODEL,
                region=economics_region,
                service=economics_service,
            )
            self._economics_recorder = recorder
        else:
            recorder.bind_call(self.llamada_id, restaurant_id=Config.RESTAURANT_ID)
        try:
            cpu = Decimal(os.getenv("ALCHIFY_CLOUD_RUN_CPU", "1"))
            # Valores por defecto reflejan la configuración comprobada en
            # producción: Alchi Burger 512 MiB; los otros servicios 1 GiB.
            default_memory = "0.5" if Config.RESTAURANT_ID == "alchi-burger" else "1"
            memory = Decimal(os.getenv("ALCHIFY_CLOUD_RUN_MEMORY_GIB", default_memory))
            if cpu > 0 and memory > 0:
                runtime_call_tracker.register(self.llamada_id, cpu=cpu, memory=memory)
                self._runtime_tracking_registered = True
        except (InvalidOperation, TypeError, ValueError):
            self.log("[ECONOMIA] Configuración Cloud Run inválida; se omite atribución de runtime.")
        try:
            self.gestor.servicio.db.source_call_id = int(llamada_id)
            self.orchestrator.pedido_source_call_id = int(llamada_id)
        except (AttributeError, TypeError, ValueError):
            pass

    async def _on_usage_metadata(self, message) -> None:
        if self._economics_recorder is None:
            return
        try:
            self._economics_recorder.record_usage_message(
                message,
                session_index=self._economics_session_index,
            )
        except Exception as error:
            self.log(f"[ECONOMIA] No se pudo capturar usage_metadata: {type(error).__name__}")
            self._economics_recorder.errors.append(type(error).__name__)

    def recibir_mulaw(self, datos_mulaw):
        if not self.activo or not datos_mulaw:
            return
        self._contar_audio("twilio_input_frames")
        self._contar_audio("twilio_input_bytes", len(datos_mulaw))
        if not self._escuchando_usuario:
            self._contar_audio("input_discarded_while_not_listening")
            if getattr(self, "_estado_audio", AudioTurnState.PROCESSING) == AudioTurnState.PLAYING:
                if getattr(self, "_descarte_cliente_iniciado_en", None) is None:
                    self._descarte_cliente_iniciado_en = time.monotonic()
                    self._descarte_cliente_iniciado_utc = datetime.now(timezone.utc)
                self._descarte_cliente_ultimo_en = time.monotonic()
                self._descarte_cliente_ultimo_utc = datetime.now(timezone.utc)
                self._frames_cliente_descartados = getattr(self, "_frames_cliente_descartados", 0) + 1
            return
        silencio = es_silencio_mulaw(datos_mulaw)
        self._contar_audio("listened_silent_frames" if silencio else "listened_active_frames")
        if not self._voz_detectada_en_turno:
            if silencio:
                self._frames_audio_activo_consecutivos = 0
            else:
                self._frames_audio_activo_consecutivos += 1
                # Tres frames de 20 ms filtran un chasquido aislado, pero
                # cancelan la espera mucho antes que el VAD remoto.
                if self._frames_audio_activo_consecutivos >= 3:
                    self._iniciar_actividad_audio_cliente("audio de Twilio")
        elif silencio:
            self._frames_silencio_consecutivos += 1
        else:
            self._frames_silencio_consecutivos = 0
        pcm_16k = self._codec_entrada.convertir(datos_mulaw)
        if pcm_16k:
            self._contar_audio("pcm_frames_queued")
            self._entrada.put_nowait(pcm_16k)
        frames_fin = max(
            1,
            (
                Config.LIVE_SILENCE_DURATION_MS
                + Config.LIVE_INPUT_CHUNK_MS
                - 1
            ) // Config.LIVE_INPUT_CHUNK_MS,
        )
        if (
            self._voz_detectada_en_turno
            and self._frames_silencio_consecutivos >= frames_fin
            and self._escuchando_usuario
        ):
            self._escuchando_usuario = False
            self._estado_audio = AudioTurnState.PROCESSING
            self._esperando_transcripcion_final = True
            self._cancelar_temporizadores_escucha()
            self._entrada.put_nowait(AUDIO_STREAM_END)
            self._timeout_audio_incomprensible_task = asyncio.create_task(
                self._reintentar_si_audio_incomprensible(self._turno_escucha)
            )
            self.log(
                "[LIVE] Fin de intervención detectado por silencio de Twilio; "
                "AUDIO_STREAM_END encolado para Gemini."
            )

    def _vaciar_entrada(self):
        """Descarta audio recibido fuera de la ventana de escucha."""
        while True:
            try:
                self._entrada.get_nowait()
            except asyncio.QueueEmpty:
                return

    def _bloquear_escucha_usuario(self, estado=AudioTurnState.PROCESSING):
        self._cancelar_temporizadores_escucha()
        self._escuchando_usuario = False
        self._estado_audio = estado
        self._vaciar_entrada()

    def _cancelar_timeout_respuesta(self):
        tarea = getattr(self, "_timeout_respuesta_task", None)
        try:
            tarea_actual = asyncio.current_task()
        except RuntimeError:
            # ``detener`` también puede invocarse durante la limpieza de un
            # stream que ya no tiene un event loop activo.
            tarea_actual = None
        if tarea and tarea is not tarea_actual and not tarea.done():
            tarea.cancel()
        self._timeout_respuesta_task = None

    def _cancelar_tarea_escucha(self, atributo):
        tarea = getattr(self, atributo, None)
        try:
            tarea_actual = asyncio.current_task()
        except RuntimeError:
            tarea_actual = None
        if tarea and tarea is not tarea_actual and not tarea.done():
            tarea.cancel()
        setattr(self, atributo, None)

    def _cancelar_temporizadores_escucha(self):
        self._cancelar_timeout_respuesta()
        self._cancelar_tarea_escucha("_timeout_audio_incomprensible_task")
        self._cancelar_tarea_escucha("_timeout_intervencion_task")

    async def _pedir_repeticion(self, turno_escucha, motivo):
        if (
            not self.activo
            or (
                not self._escuchando_usuario
                and not self._esperando_transcripcion_final
            )
            or turno_escucha != self._turno_escucha
            or self._cuelgue_pendiente
            or self._live_session is None
        ):
            return
        self.log(f"[LIVE] {motivo}; solicitando repetición.")
        if self._esperando_transcripcion_final and not self._texto_detectado_en_turno:
            self._diagnosticar("client_turn_without_transcript", severity="WARNING")
        self._diagnosticar("client_repeat_requested", severity="WARNING", reason=safe_text(motivo), voice_detected=self._voz_detectada_en_turno, text_detected=self._texto_detectado_en_turno)
        # Cualquier final que llegue después pertenece al turno que acabamos
        # de cerrar. No se vuelve a aceptar hasta que Gemini señale voz nueva.
        self._ignorar_transcripciones_hasta_nueva_voz = True
        self._esperando_transcripcion_final = False
        self._bloquear_escucha_usuario(AudioTurnState.PROCESSING)
        await self.live.descartar_respuesta_sin_transcripcion(self._live_session)
        self.live.iniciar_respuesta_interna()
        await self._live_session.send_realtime_input(
            text=(
                "El cliente no ha dado una respuesta comprensible. Di exactamente: "
                "'Perdona, no te he entendido. ¿Puedes repetírmelo, por favor?'"
            )
        )

    async def _reintentar_si_silencio(self, turno_escucha):
        """Pide una repetición si no comienza una respuesta tras abrir el micrófono."""
        try:
            await asyncio.sleep(Config.LIVE_RESPONSE_TIMEOUT_SECONDS)
            if (
                not self.activo
                or not self._escuchando_usuario
                or turno_escucha != self._turno_escucha
                or self._cuelgue_pendiente
            ):
                return
            await self._pedir_repeticion(
                turno_escucha,
                "Timeout sin detectar el inicio de una respuesta del cliente",
            )
        except asyncio.CancelledError:
            raise
        finally:
            if self._timeout_respuesta_task is asyncio.current_task():
                self._timeout_respuesta_task = None

    async def _reintentar_si_audio_incomprensible(self, turno_escucha, espera=None):
        """Interviene si hay señal de voz pero Gemini no obtiene texto."""
        try:
            await asyncio.sleep(Config.LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS if espera is None else espera)
            if self._texto_detectado_en_turno:
                return
            await self._pedir_repeticion(
                turno_escucha,
                "Audio continuo sin transcripción comprensible",
            )
        except asyncio.CancelledError:
            raise
        finally:
            if self._timeout_audio_incomprensible_task is asyncio.current_task():
                self._timeout_audio_incomprensible_task = None

    async def _limitar_intervencion(self, turno_escucha):
        """Cierra una intervención excesivamente larga sin perder lo entendido."""
        try:
            await asyncio.sleep(Config.LIVE_MAX_UTTERANCE_SECONDS)
            if (
                not self.activo
                or not self._escuchando_usuario
                or turno_escucha != self._turno_escucha
                or self._cuelgue_pendiente
                or self._live_session is None
            ):
                return
            if not self._texto_detectado_en_turno:
                await self._pedir_repeticion(
                    turno_escucha,
                    "Límite de intervención alcanzado sin habla comprensible",
                )
                return
            self.log("[LIVE] Límite de intervención alcanzado; procesando lo entendido.")
            self._ignorar_transcripciones_hasta_nueva_voz = True
            self._bloquear_escucha_usuario(AudioTurnState.PROCESSING)
            self.live.iniciar_respuesta_interna()
            await self._live_session.send_realtime_input(
                text=(
                    "La intervención actual del cliente ha alcanzado el límite de tiempo. "
                    "Responde ahora usando únicamente lo que hayas entendido de su audio. "
                    "Si era ruido, música o no guardaba relación con la conversación, "
                    "pídele brevemente que repita la respuesta. No inventes ningún dato."
                )
            )
        except asyncio.CancelledError:
            raise
        finally:
            if self._timeout_intervencion_task is asyncio.current_task():
                self._timeout_intervencion_task = None

    def _registrar_audio_cliente_descartado(self):
        frames_descartados = getattr(self, "_frames_cliente_descartados", 0)
        if frames_descartados:
            duracion_ms = frames_descartados * Config.LIVE_INPUT_CHUNK_MS
            intervalo_ms = int(
                (time.monotonic() - self._descarte_cliente_iniciado_en) * 1000
            ) if self._descarte_cliente_iniciado_en is not None else duracion_ms
            ultimo_en = getattr(self, "_descarte_cliente_ultimo_en", None)
            self.log(
                "[LIVE][AUDIO] "
                + json.dumps({
                    "evento": "audio_cliente_descartado",
                    "estado": "PLAYING",
                    "frames": frames_descartados,
                    "audio_ms": duracion_ms,
                    "intervalo_ms": intervalo_ms,
                    "inicio": getattr(self, "_descarte_cliente_iniciado_utc", None).isoformat()
                    if getattr(self, "_descarte_cliente_iniciado_utc", None) else None,
                    "fin": getattr(self, "_descarte_cliente_ultimo_utc", None).isoformat()
                    if getattr(self, "_descarte_cliente_ultimo_utc", None) else None,
                    "retraso_reapertura_ms": int((time.monotonic() - ultimo_en) * 1000)
                    if ultimo_en is not None else 0,
                }, sort_keys=True)
            )
        self._frames_cliente_descartados = 0
        self._descarte_cliente_iniciado_en = None
        self._descarte_cliente_iniciado_utc = None
        self._descarte_cliente_ultimo_en = None
        self._descarte_cliente_ultimo_utc = None

    def _habilitar_escucha_usuario(self):
        if not self.activo or self._cuelgue_pendiente:
            return
        # Cada apertura de micrófono representa un turno nuevo. Si quedase un
        # temporizador de un turno anterior, nunca debe poder hablar por él.
        self._cancelar_temporizadores_escucha()
        self._registrar_audio_cliente_descartado()
        self._vaciar_entrada()
        self._escuchando_usuario = True
        self._estado_audio = AudioTurnState.LISTENING
        self._turno_escucha += 1
        self._diagnosticar("client_listening_started")
        self._voz_detectada_en_turno = False
        self._texto_detectado_en_turno = False
        self._frames_audio_activo_consecutivos = 0
        self._frames_silencio_consecutivos = 0
        self._esperando_transcripcion_final = False
        self.live.esperar_respuesta_cliente()
        if self._live_session is not None:
            self._entrada.put_nowait(AUDIO_STREAM_START)
        if self._live_session is not None:
            self._timeout_respuesta_task = asyncio.create_task(
                self._reintentar_si_silencio(self._turno_escucha)
            )
        self.log("[LIVE] Audio de cliente habilitado tras finalizar la locución del asistente.")

    def detener(self):
        if not self.activo:
            return
        self._registrar_audio_cliente_descartado()
        self._cancelar_temporizadores_escucha()
        self._response_wait.cancel()
        self.activo = False
        self._entrada.put_nowait(_FIN)

    async def _fuente_audio(self):
        while self.activo:
            item = await self._entrada.get()
            if item is _FIN:
                return
            if item is AUDIO_STREAM_START or item is AUDIO_STREAM_END:
                yield item
                continue
            if not self._escuchando_usuario:
                # Nunca reenviar audio que haya llegado mientras hablaba el asistente.
                self._contar_audio("queued_pcm_discarded")
                continue
            self._contar_audio("pcm_frames_yielded")
            yield item

    async def _enviar_json(self, datos):
        await self._stream_adjuntado.wait()
        async with self._send_lock:
            await self.ws.send_text(json.dumps(datos))

    def _encolar_frame(self, frame):
        if isinstance(frame, bytes) and self._response_wait.active:
            self._diagnosticar('response_audio_ready')
            self._response_wait.cancel()
        self._salida.put_nowait((self._generacion_audio, frame))

    def _encolar_audio_final(self, frame):
        """Envía la despedida sin arrastrar silencio terminal de Gemini."""

        if es_silencio_mulaw(frame):
            self._silencio_final_pendiente.append(frame)
            return

        for frame_silencioso in self._silencio_final_pendiente:
            self._encolar_frame(frame_silencioso)
            self._frames_audio_final_enviados += 1
        self._silencio_final_pendiente.clear()
        self._encolar_frame(frame)
        self._frames_audio_final_enviados += 1

    async def _guardar_reserva_historial(
        self,
        reserva_id: int | None,
        codigo: str | None,
        proveedor: str | None = None,
        reserva_externa_id: str | None = None,
    ):
        if self.historial is None or self.llamada_id is None:
            return
        if reserva_id is None and not codigo and not reserva_externa_id:
            return
        try:
            await asyncio.to_thread(
                self.historial.guardar_reserva,
                self.llamada_id,
                reserva_id,
                codigo,
                proveedor,
                reserva_externa_id,
            )
        except Exception as error:
            self.log(f"[HISTORIAL] No se pudo asociar la reserva: {error}")

    def _marcar_saludo_listo(self):
        if self._saludo_completado:
            return
        self._saludo_completado = True
        self._latencia_saludo_inicial_s = time.monotonic() - self._inicio_llamada
        self.log(
            f"[LATENCIA] L0 saludo listo: {self._latencia_saludo_inicial_s:.2f}s"
        )

    def obtener_log_conversacion(self) -> str:
        return "\n".join(self._log_conversacion)

    def _registrar_linea_conversacion(self, emisor: str, texto: str) -> None:
        texto_limpio = str(texto or "").strip()
        if texto_limpio:
            marca_tiempo = datetime.now(
                timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            self._log_conversacion.append(f"[{marca_tiempo}] {emisor}: {texto_limpio}")

    def _clasificar_historial_pendiente(self, estado: str) -> None:
        """Clasifica solo llamadas que todavía no completaron una gestión."""
        if self._historial_estado == "en_curso":
            self._historial_estado = estado

    async def finalizar_historial(
        self,
        log_crudo: str | None = None,
        log_real: str | None = None,
    ):
        if self._historial_finalizado or self.historial is None or self.llamada_id is None:
            return
        self._historial_finalizado = True
        # El WebSocket puede cerrarse justo después de que el bot solicite el
        # cuelgue. En ese caso no pasa por ninguna rama de error/abandono, por
        # lo que el estado inicial ``en_curso`` no debe persistirse.
        self._clasificar_historial_pendiente(
            "completada" if self._cierre_confirmado else "abandonada"
        )
        self._cerrar_tracking_economia()
        metrics = CallHistoryMetrics(
            saludo_inicial_s=self._latencia_saludo_inicial_s,
            turnos_s=tuple(self._latencias_turno_s),
        )
        try:
            await asyncio.to_thread(
                self.historial.finalizar_llamada,
                llamada_id=self.llamada_id,
                estado=self._historial_estado,
                metrics=metrics,
                log_crudo=log_crudo,
                log_real=log_real,
                finalizada_en=self._finalizada_en,
                transferida_a=self._transferida_a,
                call_sid=self.call_sid,
                economics_recorder=getattr(self, "_economics_recorder", None),
                economics_runtime_snapshot=runtime_snapshot(
                    service=os.getenv("K_SERVICE"),
                    revision=os.getenv("K_REVISION"),
                    cpu=os.getenv("ALCHIFY_CLOUD_RUN_CPU"),
                    memory=os.getenv(
                        "ALCHIFY_CLOUD_RUN_MEMORY_GIB",
                        "0.5" if Config.RESTAURANT_ID == "alchi-burger" else "1",
                    ),
                    concurrency=(
                        int(os.getenv("ALCHIFY_CLOUD_RUN_CONCURRENCY", "0"))
                        if os.getenv("ALCHIFY_CLOUD_RUN_CONCURRENCY")
                        else (80 if Config.RESTAURANT_ID == "alchi-burger" else 4)
                    ),
                ),
            )
        except Exception as error:
            self.log(f"[HISTORIAL] No se pudo cerrar la llamada: {error}")

    def _cerrar_tracking_economia(self) -> None:
        """Cierra la atribución local de Cloud Run sin afectar al cierre de voz."""

        if not getattr(self, "_runtime_tracking_registered", False):
            return
        llamada_id = getattr(self, "llamada_id", None)
        if llamada_id is None:
            return
        try:
            self._runtime_allocation = runtime_call_tracker.unregister(llamada_id)
            recorder = getattr(self, "_economics_recorder", None)
            if recorder is not None:
                recorder.runtime_allocation = {
                    key: str(value) if isinstance(value, Decimal) else value
                    for key, value in self._runtime_allocation.items()
                }
        except Exception as error:
            self.log(f"[ECONOMIA] No se pudo cerrar el tracker Cloud Run: {type(error).__name__}")
        finally:
            self._runtime_tracking_registered = False

    async def _on_audio(self, pcm_24k):
        self._contar_audio("gemini_output_chunks")
        self._contar_audio("gemini_output_bytes", len(pcm_24k))
        # En cuanto empieza la respuesta, cerrar la entrada y descartar tanto
        # frames nuevos como cualquier resto pendiente del turno anterior.
        self._bloquear_escucha_usuario(AudioTurnState.PLAYING)
        if not self._primer_audio_gemini_event.is_set():
            self._primer_audio_gemini_event.set()
            self.log(
                "[LATENCIA] Prewarm Gemini -> primer chunk: "
                f"{time.monotonic() - self._prewarm_iniciado_en:.2f}s"
            )
        if self._esperando_despedida:
            self._esperando_despedida = False

        if self._turno_iniciado_en is not None:
            latencia_s = time.monotonic() - self._turno_iniciado_en
            self._latencias_turno_s.append(latencia_s)
            self._turno_iniciado_en = None
            self.log(f"[LATENCIA] LIVE turno -> primer audio: {latencia_s:.2f}s")
            
        if self._tool_response_at is not None:
            latencia = time.monotonic() - self._tool_response_at
            self.log(f"[LATENCIA] LIVE tool response -> primer audio: {latencia:.2f}s")
            self._tool_response_at = None
        es_audio_final = self._cuelgue_pendiente
        if es_audio_final:
            self._audio_terminal_iniciado = True
        for frame in self._codec_salida.convertir(pcm_24k):
            self._turno_audio_emitido = True
            if es_audio_final:
                self._encolar_audio_final(frame)
            else:
                self._encolar_frame(frame)

    async def _on_interrupted(self):
        # La sesión se configura con NO_INTERRUPTION. Si el proveedor emite
        # esta señal de todos modos, nunca se limpia la cola de Twilio ni se
        # corta la locución que ya está reproduciéndose.
        self.log("[LIVE] Señal de interrupción ignorada (modo sin interrupciones).")

    def _iniciar_actividad_audio_cliente(self, origen):
        if not self._escuchando_usuario:
            return
        if self._voz_detectada_en_turno:
            return
        self._voz_detectada_en_turno = True
        self._ignorar_transcripciones_hasta_nueva_voz = False
        self._cancelar_timeout_respuesta()
        if self._live_session is None:
            return
        turno = self._turno_escucha
        self._timeout_intervencion_task = asyncio.create_task(
            self._limitar_intervencion(turno)
        )
        self.log(
            f"[LIVE] Inicio de respuesta detectado por {origen}; "
            "timeout de espera cancelado."
        )

    async def _on_input_activity(self, estado):
        if estado != "start":
            return
        # ACTIVITY_START y SOS pueden representar el mismo inicio. La señal
        # local de Twilio puede haberse adelantado y, en ese caso, no se
        # vuelven a crear los temporizadores.
        self._iniciar_actividad_audio_cliente("VAD de Gemini")

    async def _on_input_transcription(self, texto, final):
        texto_limpio = texto.strip()
        if not texto_limpio or (
            not self._escuchando_usuario
            and not self._esperando_transcripcion_final
        ):
            return False
        if self._ignorar_transcripciones_hasta_nueva_voz:
            self._contar_audio("late_transcripts_discarded")
            self.log("[LIVE] Transcripción tardía de un turno cerrado descartada.")
            return False

        # Una parcial no debe cerrar el turno, pero demuestra inmediatamente
        # que el usuario está hablando y que el audio es comprensible.
        if not self._voz_detectada_en_turno:
            # Gemini puede publicar el texto parcial antes que ACTIVITY_START.
            # En ese orden también debe existir el límite absoluto del turno.
            self._voz_detectada_en_turno = True
            self._timeout_intervencion_task = asyncio.create_task(
                self._limitar_intervencion(self._turno_escucha)
            )
        self._texto_detectado_en_turno = True
        self._cancelar_timeout_respuesta()
        self._cancelar_tarea_escucha("_timeout_audio_incomprensible_task")

        if final:
            self._cliente_ha_hablado = True
            self._contar_audio("client_final_transcripts")
            self._diagnosticar("client_transcription_final", transcript_characters=len(texto_limpio))
            self._esperando_transcripcion_final = False
            # Cierra el turno en cuanto Gemini reconoce la frase final. Antes
            # se hacía al llegar el primer audio de respuesta: durante esa
            # ventana podían colarse frames del siguiente comentario del
            # cliente y truncar la confirmación que empezaba a reproducirse.
            self._bloquear_escucha_usuario(AudioTurnState.PROCESSING)
            self._turno_iniciado_en = time.monotonic()
            self.live.allow_mutations = True
            self._response_wait.start()
            self.orchestrator.registrar_turno_cliente(texto_limpio)
            if self.orchestrator.debe_retener_audio_proximo_turno():
                self.live.retener_siguiente_respuesta_para_herramienta()
            self.log(f"[LIVE] Usuario: {texto_limpio!r}")
            self._registrar_linea_conversacion("Cliente", texto_limpio)

    def _on_input_unrecognized(self):
        if not self._esperando_transcripcion_final or self._texto_detectado_en_turno:
            return
        # El cierre de Gemini no garantiza que ya haya llegado la transcripción.
        # Reutilizamos la recuperación existente sin bloquear el receptor.
        self._cancelar_tarea_escucha("_timeout_audio_incomprensible_task")
        self._timeout_audio_incomprensible_task = asyncio.create_task(
            self._reintentar_si_audio_incomprensible(self._turno_escucha, espera=0.4)
        )

    async def _on_output_transcription(self, texto, final):
        if texto:
            self._transcripcion_salida.append(texto)
        if final:
            frase = "".join(self._transcripcion_salida).strip()
            if frase:
                self.log(f"[LIVE] Asistente: {frase!r}")
                restaurant = getattr(self, "restaurant", None) or get_restaurant_config()
                self._registrar_linea_conversacion(restaurant.assistant_name, frase)
                orchestrator = getattr(self, "orchestrator", None)
                if orchestrator is not None:
                    orchestrator.registrar_turno_asistente(frase)
            self._transcripcion_salida.clear()

    def _on_turn_complete(self):
        if not self._saludo_completado:
            self._marcar_saludo_listo()
            self.log("[LIVE] Saludo inicial por LLM completado.")
        if self._cuelgue_pendiente and not self._esperando_despedida and not self._mark_enviado:
            silencio_descartado_ms = len(self._silencio_final_pendiente) * 20
            if silencio_descartado_ms:
                self.log(
                    f"[LIVE] Descartados {silencio_descartado_ms}ms de silencio final antes de colgar."
                )
            self._silencio_final_pendiente.clear()
            self.log(
                "[LIVE] Audio audible de despedida enviado a Twilio: "
                f"{self._frames_audio_final_enviados * 20}ms."
            )
            self._enviar_mark_cuelgue()
        elif not self._cuelgue_pendiente:
            self._enviar_marca_reanudar_escucha()

    def _enviar_marca_reanudar_escucha(self):
        """Programa la reapertura del micrófono al terminar el audio audible."""
        if self._marca_escucha_pendiente is not None:
            return
        if not self._turno_audio_emitido:
            # Un turno sin audio no tiene nada que esperar en Twilio.
            self._habilitar_escucha_usuario()
            return
        self._turno_audio_emitido = False
        self._contador_marcas_escucha += 1
        self._marca_escucha_pendiente = (
            f"assistant-listen-{self.stream_sid}-{self._contador_marcas_escucha}"
        )
        self._encolar_frame(_MARCA_REANUDAR_ESCUCHA)

    async def _on_tool_response(self, function_call, function_response):
        resultado = function_response.response or {}
        tool_state = resultado.get("estado")
        self._diagnosticar(
            "tool_result", tool=function_call.name,
            success=resultado.get("exito") if isinstance(resultado.get("exito"), bool) else None,
            result_state=tool_state if isinstance(tool_state, str) and re.fullmatch(r"[a-z_]{1,80}", tool_state) else None,
            has_error=bool(resultado.get("error")),
        )
        self.log(f"[LIVE] Herramienta {function_call.name} ejecutada. Resultado: {resultado}")
        self._estado_audio = AudioTurnState.PROCESSING
        self._tool_response_at = time.monotonic()

        codigo = None
        reserva_id = None
        proveedor = None
        reserva_externa_id = None
        if isinstance(resultado, dict):
            codigo = resultado.get("codigo") or resultado.get("nuevo_codigo")
            reserva_id = resultado.get("reserva_id")
            proveedor = resultado.get("provider")
            reserva_externa_id = resultado.get("external_id")
            reserva = resultado.get("reserva")
            if isinstance(reserva, dict):
                reserva_id = reserva_id or reserva.get("id")
                codigo = codigo or reserva.get("codigo_confirmacion") or reserva.get("codigo")
        local_reserva_id = None
        if not proveedor and reserva_id is not None:
            try:
                local_reserva_id = int(reserva_id)
            except (TypeError, ValueError):
                local_reserva_id = None
        if proveedor and reserva_externa_id is None and reserva_id is not None:
            reserva_externa_id = str(reserva_id)
        if local_reserva_id is not None or codigo or reserva_externa_id:
            await self._guardar_reserva_historial(
                local_reserva_id,
                str(codigo) if codigo else None,
                str(proveedor) if proveedor else None,
                str(reserva_externa_id) if reserva_externa_id else None,
            )
        
        if (function_call.name in TERMINAL_RESERVATION_TOOLS or function_call.name == "confirmar_pedido") and resultado.get("exito"):
            # Una gestión ya confirmada convierte la llamada en completada aunque
            # el cliente continúe conversando y sea quien cuelgue más adelante.
            self._historial_estado = "completada"
            if Config.COLGAR_LLAMADA:
                self._accion_final = "colgar"
                self._cuelgue_pendiente = True
                self._esperando_despedida = True
        elif function_call.name == "transferir_a_camarero" and resultado.get("exito"):
            self._accion_final = "transferir"
            self._cuelgue_pendiente = True
            self._esperando_despedida = True

    def _enviar_mark_cuelgue(self):
        self._mark_enviado = True
        self._encolar_frame(_MARCA_FIN)

    async def _colgar(self):
        self.activo = False
        self._cierre_confirmado = True
        self._finalizada_en = datetime.now(timezone.utc)

        if self._accion_final == "transferir":
            # Twilio solo puede redirigir esta llamada a través del <Redirect>
            # que sigue al <Connect><Stream> en /voice, una vez el WebSocket se
            # cierra; la API REST no permite modificar una llamada mientras el
            # stream sigue conectado. El webhook /voice/post-stream consulta
            # este estado para decidir el <Dial> hacia el camarero.
            self.log("[LIVE] Cerrando el stream para transferir la llamada a un camarero.")
            self._historial_estado = "transferida"
            self._transferida_a = getattr(self, "_transfer_phone", Config.TRANSFER_PHONE_NUMBER)
        elif self._accion_final == 'error':
            self._clasificar_historial_pendiente('error')
        else:
            self._historial_estado = "completada"

        self.log("[LIVE] Cerrando llamada.")
        self._diagnosticar("call_close_requested", action=self._accion_final, history_state=self._historial_estado, transfer_destination_configured=bool(self._transferida_a))
        await self._enviar_json({"event": "clear", "streamSid": self.stream_sid})
        self.ws.application_state.cuelgue_requerido = True

    async def _forzar_cuelgue(self):
        await asyncio.sleep(30)
        if self.activo:
            self.log("[LIVE] Timeout esperando mark de Twilio; cerrando llamada.")
            await self._colgar()

    async def _enviar_audio_twilio(self):
        await self._stream_adjuntado.wait()
        while self.activo:
            try:
                item = await asyncio.wait_for(self._salida.get(), timeout=0.1)
                gen, frame = item
                if gen != self._generacion_audio:
                    continue

                if frame is _MARCA_FIN:
                    self._marca_final_enviada_en = time.monotonic()
                    await self._enviar_json({
                        "event": "mark",
                        "streamSid": self.stream_sid,
                        "mark": {"name": self._mark_nombre}
                    })
                    self.log("[LIVE] Marcador de cierre enviado a Twilio; esperando el final de audio.")
                    if not self._timeout_cuelgue_task:
                        self._timeout_cuelgue_task = asyncio.create_task(self._forzar_cuelgue())
                    continue

                if frame is _MARCA_REANUDAR_ESCUCHA:
                    if self._marca_escucha_pendiente:
                        await self._enviar_json({
                            "event": "mark",
                            "streamSid": self.stream_sid,
                            "mark": {"name": self._marca_escucha_pendiente},
                        })
                    continue

                payload = base64.b64encode(frame).decode("utf-8")
                msg = {
                    "event": "media",
                    "streamSid": self.stream_sid,
                    "media": {"payload": payload}
                }
                await self._enviar_json(msg)
                self._contar_audio("twilio_output_frames")

                if not self._primer_frame_enviado:
                    self._primer_frame_enviado = True
                    latencia = time.monotonic() - self._inicio_llamada
                    self.log(f"[LATENCIA] L0 (primer audio a Twilio): {latencia:.2f}s")
                    if self._stream_adjuntado_en is not None:
                        self.log(
                            "[LATENCIA] /media -> primer audio a Twilio: "
                            f"{time.monotonic() - self._stream_adjuntado_en:.2f}s"
                        )
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self._diagnosticar("twilio_send_failed", severity="ERROR", error=error_details(e))
                self.log(f"[LIVE] Error en envío a Twilio: {e}")
                break

    async def _ejecutar_sesion_live(self, frames_saludo, reconexiones, session_handle):
        recovery_catalog = ''
        if reconexiones:
            from alchify.restaurant.catalog import catalog_context
            recovery_catalog = ('[ACTUALIZACIÓN AUTORITATIVA DE CARTA: sustituye la instantánea anterior]\n'
                                + catalog_context() + '\n')
        self._live_phase = "connect"
        self._economics_session_index = reconexiones
        self._diagnosticar("live_connect_attempt", resumable=bool(session_handle))
        economics_recorder = getattr(self, "_economics_recorder", None)
        if economics_recorder is not None:
            economics_recorder.start_session(
                reconexiones,
                stable_connection_id(
                    economics_recorder.call_id or f"prewarm:{self.call_sid or self.stream_sid}",
                    reconexiones,
                ),
            )
        async with self.live.conectar(session_handle=session_handle) as session:
            self._live_session = session
            self._live_phase = "opening_prompt"
            self._diagnosticar("live_connected", resumable=bool(session_handle))
            if not self.prewarm_ready_event.is_set():
                self.prewarm_ready_event.set()
                self.log(
                    "[LATENCIA] /voice -> Gemini conectado: "
                    f"{time.monotonic() - self._prewarm_iniciado_en:.2f}s"
                )
            if reconexiones and (getattr(self, "_cliente_ha_hablado", False) or self._voz_detectada_en_turno):
                self._bloquear_escucha_usuario(AudioTurnState.PROCESSING)
                self.live.iniciar_respuesta_interna()
                self.log(
                    "[LIVE] Sesión de Gemini Live recuperada; "
                    "retomando el diálogo sin atribuir el fallo al audio del cliente."
                )
                contexto_recuperacion = (
                    ("Conserva todo el contexto anterior." if session_handle else
                     "Diálogo previo, solo como contexto:\n" + self.obtener_log_conversacion())
                    + "\nEstado autoritativo del pedido: "
                    + json.dumps(self.orchestrator._pedido_flujo.estado_publico(), ensure_ascii=False)
                    + "\nSi hay resultado registrado, comunica su referencia y estado sin repetir herramientas. "
                    "Si solo hay borrador o propuesta, consérvalo sin alterarlo. "
                    "La recuperación no representa una nueva aceptación del cliente."
                )
                await session.send_realtime_input(
                    text=recovery_catalog + (
                        "Ha habido un problema técnico al procesar la solicitud. "
                        f"{contexto_recuperacion} No uses herramientas durante este aviso. "
                        "Si no hay pedido registrado, di: 'Perdona, he tenido un problema "
                        "al procesar la solicitud. Repíteme lo último para continuar, por favor.' No supongas ningún dato "
                        "ni afirmes que no escuchas al cliente: conserva su última transcripción."
                    )
                )
            elif reconexiones and self._saludo_completado:
                self.live.iniciar_respuesta_interna()
                self._diagnosticar("recovery_without_client_input")
                await session.send_realtime_input(text=recovery_catalog + (
                    "Todavía no hay una petición del cliente. Pregunta brevemente en qué puedes ayudarle. "
                    "No inventes una reserva anterior ni pidas repetir algo que no ha dicho."
                ))
            elif frames_saludo:
                self.log("[LIVE] Sesión de Gemini Live conectada. Escuchando flujo de audio del usuario...")
            else:
                self.log("[LIVE] Solicitando saludo inicial al modelo Gemini Live...")
                self.live.iniciar_respuesta_interna()
                await session.send_realtime_input(
                    text=recovery_catalog + (
                        "El cliente acaba de llamar. Inicia ahora la conversación con "
                        "un saludo breve, espontáneo y natural, adecuado al restaurante "
                        "y al momento del día. Si las instrucciones específicas de la sede "
                        "fijan un saludo, respétalo; en caso contrario, improvísalo sin leer "
                        "una frase prefijada. Este es el único saludo de la llamada; "
                        "en los turnos posteriores no vuelvas a saludar."
                    )
                )

            self._live_phase = "streaming"
            tarea_envio = asyncio.create_task(self._tarea_live_diagnosticada(
                self.live.enviar_audio(session, self._fuente_audio(), 16000), "send_audio"
            ))
            tarea_recepcion = asyncio.create_task(
                self._tarea_live_diagnosticada(self.live.recibir(
                    session,
                    on_audio=self._on_audio,
                    on_interrupted=self._on_interrupted,
                    on_input_unrecognized=self._on_input_unrecognized,
                    on_input_activity=self._on_input_activity,
                    on_input_transcription=self._on_input_transcription,
                    on_output_transcription=self._on_output_transcription,
                    on_turn_complete=self._on_turn_complete,
                    on_tool_response=self._on_tool_response,
                    on_usage_metadata=self._on_usage_metadata,
                ), "receive")
            )
            try:
                await asyncio.gather(tarea_envio, tarea_recepcion)
            finally:
                for tarea in (tarea_envio, tarea_recepcion):
                    if not tarea.done():
                        tarea.cancel()
                await asyncio.gather(
                    tarea_envio,
                    tarea_recepcion,
                    return_exceptions=True,
                )
            self._live_phase = "session_close"

    async def ejecutar(self):
        self._diagnosticar(
            "call_session_start", assistant_config_source="cloud_run_environment",
            dynamic_greeting=self._saludo_dinamico, voice=Config.LIVE_VOICE_NAME,
            transfer_enabled=Config.TRANSFER_ENABLED, transfer_destination_configured=bool(Config.TRANSFER_PHONE_NUMBER),
            transfer_caller_id_configured=bool(Config.TRANSFER_CALLER_ID),
            transfer_caller_id_source="explicit" if os.getenv("TRANSFER_CALLER_ID") else "service_sender",
            response_timeout_s=Config.LIVE_RESPONSE_TIMEOUT_SECONDS,
            unintelligible_timeout_s=Config.LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS,
        )
        self.log("[LIVE] Iniciando sesión.")
        self.log(
            "[LIVE] SALUDO_GRABACION=true. Preparando saludo con Gemini Live."
            if self._saludo_dinamico else
            "[LIVE] SALUDO_GRABACION=false. Usando saludo WAV pregrabado."
        )
        task_twilio = asyncio.create_task(self._enviar_audio_twilio())
        try:
            frames_saludo = [] if self._saludo_dinamico else cargar_saludo_mulaw(Config.LIVE_VOICE_NAME)
            if frames_saludo:
                duracion_ms = len(frames_saludo) * 20
                self.log(f"[LIVE] Emitiendo saludo inicial pregrabado a Twilio ({duracion_ms}ms)...")
                for frame in frames_saludo:
                    self._encolar_frame(frame)
                self._marcar_saludo_listo()
                self._estado_audio = AudioTurnState.PLAYING
                self._turno_audio_emitido = True
                self._enviar_marca_reanudar_escucha()
                # Esperar a que la cola de salida se vacíe para garantizar que Twilio reciba TODOS
                # los frames antes de que conectar() con Google pueda bloquear el event loop
                while not self._salida.empty() and self.activo:
                    await asyncio.sleep(0.01)
                await asyncio.sleep(0.05)

            reconexiones = 0
            session_handle = None
            while self.activo:
                try:
                    tarea_sesion = asyncio.create_task(self._ejecutar_sesion_live(
                        frames_saludo, reconexiones, session_handle))
                    tarea_espera = asyncio.create_task(self._response_wait.wait_expired())
                    try:
                        terminadas, _ = await asyncio.wait(
                            (tarea_sesion, tarea_espera), return_when=asyncio.FIRST_COMPLETED)
                        for tarea in terminadas:
                            tarea.result()
                    finally:
                        for tarea in (tarea_sesion, tarea_espera):
                            if not tarea.done():
                                tarea.cancel()
                        await asyncio.gather(tarea_sesion, tarea_espera, return_exceptions=True)
                        self._response_wait.cancel()
                    break
                except Exception as error:
                    response_timeout = isinstance(error, LiveResponseTimeout)
                    session_handle = None if response_timeout else self.live.session_handle
                    self._diagnosticar("live_session_failed", severity="ERROR", error=error_details(error), resumable=bool(session_handle), reconnects_used=reconexiones, retryable_close=_es_cierre_live_recuperable(error))
                    if (
                        reconexiones >= _MAX_RECONEXIONES_LIVE
                        or not self.activo
                        or (self._cuelgue_pendiente and not response_timeout)
                        or not (response_timeout or _es_cierre_live_recuperable(error))
                    ):
                        if response_timeout or reconexiones:
                            self._clasificar_historial_pendiente('error')
                            self.log(f'[LIVE] Recuperación agotada: tipo={type(error).__name__}.')
                            await self._avisar_fallo_conexion()
                            break
                        raise
                    # Un commit protegido por shield termina antes de reconstruir contexto.
                    await asyncio.gather(*set(self.orchestrator._en_curso.values()), return_exceptions=True)
                    if self.orchestrator._pedido_flujo.estado_publico().get('resultado', {}).get('exito'):
                        self._historial_estado = 'completada'
                        if Config.COLGAR_LLAMADA:
                            self._accion_final = 'colgar'
                            self._cuelgue_pendiente = True
                            self._esperando_despedida = True
                    self._limpiar_transporte_live()
                    self.live.reset_for_recovery()
                    self._response_wait.start()
                    reconexiones += 1
                    self._diagnosticar("live_reconnect_scheduled", severity="WARNING", next_session_index=reconexiones, resumable=bool(session_handle))
                    codigo, motivo = _detalle_cierre_live(error)
                    self._live_session = None
                    self.log(
                        "[LIVE] Conexión de Gemini interrumpida; "
                        f"reconectando ({reconexiones}/{_MAX_RECONEXIONES_LIVE}, "
                        f"código={codigo}, motivo={motivo or str(error)!r}, "
                        f"sesión_reanudable={'sí' if session_handle else 'no'})."
                    )
                    await asyncio.sleep(_ESPERA_RECONEXION_LIVE_S)
        except Exception as e:
            self._clasificar_historial_pendiente("error")
            self._diagnosticar("call_failed", severity="ERROR", error=error_details(e))
            codigo, motivo = _detalle_cierre_live(e)
            self.log(
                "[LIVE] Excepción en bucle principal: "
                f"tipo={type(e).__name__}, código={codigo}, "
                f"motivo={motivo or str(e)!r}."
            )
        finally:
            self._diagnosticar("call_session_end", history_state=self._historial_estado, action=self._accion_final)
            self._live_session = None
            self.detener()
            self._cerrar_tracking_economia()
            task_twilio.cancel()

        self.log("[LIVE] Sesión finalizada.")

    async def procesar_evento_twilio(self, msg_json):
        evento = msg_json.get("event")
        if evento == "media":
            payload = msg_json["media"]["payload"]
            self.recibir_mulaw(base64.b64decode(payload))
        elif evento == "mark":
            nombre_mark = msg_json["mark"]["name"]
            if nombre_mark == self._mark_nombre:
                espera_s = (
                    time.monotonic() - self._marca_final_enviada_en
                    if self._marca_final_enviada_en is not None
                    else None
                )
                detalle = f" ({espera_s:.2f}s tras el marcador)" if espera_s is not None else ""
                self.log(f"[LIVE] Twilio confirmó la reproducción del audio final{detalle}.")
                await self._colgar()
            elif nombre_mark == self._marca_escucha_pendiente:
                self._marca_escucha_pendiente = None
                self._habilitar_escucha_usuario()
        elif evento == "stop":
            self.log("[LIVE] Stream detenido por Twilio.")
            self.detener()


async def gestionar_media_live(
    ws, cliente_texto, carta_md, horario_md, logger=print, live_call_manager=None,
):
    logger("[LIVE] Conexión WebSocket de Twilio aceptada.")
    stream_sid = None
    telefono = None
    controlador = None
    call_logger = None
    historial = ConversationAuditService()
    llamada_id = None
    tarea_ejecucion = None

    try:
        while True:
            msg = await ws.receive_text()
            datos = json.loads(msg)
            evento = datos.get("event")
            
            if evento == "connected":
                logger("[LIVE] Twilio 'connected' event recibido, esperando 'start'...")
                continue
                
            if evento == "start":
                start = datos.get("start", {})
                stream_sid = start.get("streamSid") or datos.get("streamSid")
                params = start.get("customParameters", {}) or {}
                telefono = params.get("From") or params.get("telefono") or "desconocido"
                call_sid = start.get("callSid") or params.get("callSid")
                
                call_logger = get_call_logger(telefono)
                logger = lambda msg: call_logger.info(msg)
                
                logger(f"[LIVE] Start recibido: streamSid={stream_sid}, callSid={call_sid}")

                try:
                    llamada_id = await asyncio.to_thread(
                        historial.iniciar_llamada,
                        telefono=telefono,
                        call_sid=call_sid,
                    )
                except Exception as error:
                    logger(f"[HISTORIAL] No se pudo iniciar el historial: {error}")

                pending = await live_call_manager.take(call_sid) if live_call_manager else None
                if pending and hasattr(pending.controller, "conservar_diagnostico_prewarm"):
                    pending.controller.conservar_diagnostico_prewarm(logger, llamada_id)
                if pending and pending.controller.activo:
                    controlador = pending.controller
                    controlador.log = logger
                    controlador.historial = historial
                    controlador._configurar_economia(llamada_id, call_sid) if llamada_id is not None else None
                    controlador.adjuntar_stream(ws, stream_sid, telefono)
                    tarea_ejecucion = pending.task
                    logger(
                        "[LATENCIA] /media asociada a prewarm: "
                        f"{time.monotonic() - pending.created_at:.2f}s"
                    )
                else:
                    # Si Gemini falló antes de que Twilio abriera el stream,
                    # conservamos una llamada útil con el WAV histórico.
                    if pending:
                        logger("[LIVE] Prewarm fallido; activando fallback de saludo WAV.")
                    controlador = ControladorTelefoniaLive(
                        ws, stream_sid, telefono, cliente_texto, carta_md, horario_md,
                        logger=logger, historial=historial, llamada_id=llamada_id,
                        call_sid=call_sid, saludo_dinamico=False if pending else None,
                    )
                    tarea_ejecucion = asyncio.create_task(controlador.ejecutar())
                # Solo el CallSid del evento start identifica la llamada para el alta.
                media_call_sid = start.get("callSid")
                controlador.orchestrator.twilio_booking = True
                controlador.orchestrator.twilio_call_sid = (
                    media_call_sid if isinstance(media_call_sid, str)
                    and re.fullmatch(r"CA[0-9a-fA-F]{32}", media_call_sid) else None
                )
                controlador.gestor.servicio.db.voice_call_sid = controlador.orchestrator.twilio_call_sid
                break
            else:
                logger(f"[LIVE] Evento inesperado esperando inicio: {evento}")
                return
        
        while controlador.activo:
            try:
                mensaje = await asyncio.wait_for(ws.receive_text(), timeout=1.0)
                await controlador.procesar_evento_twilio(json.loads(mensaje))
            except asyncio.TimeoutError:
                continue
    except Exception as e:
        if controlador:
            controlador._clasificar_historial_pendiente("error")
            controlador._diagnosticar("twilio_receive_failed", severity="WARNING" if type(e).__name__ == "WebSocketDisconnect" else "ERROR", error=error_details(e))
        logger(f"[LIVE] Error en bucle de WebSocket: {e}")
    finally:
        if controlador:
            controlador.detener()
            if tarea_ejecucion is not None and not tarea_ejecucion.done():
                if getattr(controlador, "_cierre_confirmado", False):
                    tarea_ejecucion.cancel()
                    await asyncio.gather(tarea_ejecucion, return_exceptions=True)
                else:
                    try:
                        await asyncio.wait_for(asyncio.shield(tarea_ejecucion), timeout=5)
                    except asyncio.TimeoutError:
                        controlador._clasificar_historial_pendiente("abandonada")
                        tarea_ejecucion.cancel()
                        await asyncio.gather(tarea_ejecucion, return_exceptions=True)
                    except Exception:
                        controlador._clasificar_historial_pendiente("error")
            log_real = obtener_log_crudo(call_logger) if call_logger else None
            await controlador.finalizar_historial(
                log_crudo=controlador.obtener_log_conversacion(),
                log_real=log_real,
            )
        if call_logger:
            close_call_logger(call_logger)
