"""Controlador asíncrono de Twilio Media Streams para Gemini Live."""

import asyncio
import base64
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt, recordatorio_estilo_live
from alchify.reservations import GestorReservas
from alchify.voice.live.client import crear_configuracion_live, obtener_cliente_live
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.session import GeminiLiveSession
from alchify.voice.live.tools import obtener_herramientas_live
from alchify.restaurant.runtime import get_restaurant_config

from .audio import (
    LiveToTwilioAudio,
    TwilioToLiveAudio,
    cargar_saludo_mulaw,
    es_silencio_mulaw,
    trocear_frames,
)
from .history import CallHistoryMetrics, ConversationAuditService
from alchify.economics.service import (
    CallEconomicsRecorder,
    runtime_call_tracker,
    runtime_snapshot,
    stable_connection_id,
)
from .logger import close_call_logger, get_call_logger, obtener_log_crudo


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
        # La entrada de Twilio nunca se acumula mientras el asistente habla.
        # Se habilita únicamente tras recibir el ``mark`` que confirma que el
        # último audio enviado ya se ha reproducido al cliente.
        self._escuchando_usuario = False
        self._estado_audio = "PROCESSING"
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
        self._ignorar_transcripciones_hasta_nueva_voz = False
        self._live_session = None

        # Normalizar el teléfono del llamante: quitar prefijo +34 y dejar solo 9 dígitos si es posible
        _tel_raw = str(telefono or "").strip()
        _tel_limpio = _tel_raw.replace("+34", "").replace("+", "").replace(" ", "").replace("-", "")
        _telefono_llamante = _tel_limpio if (_tel_limpio.isdigit() and len(_tel_limpio) >= 9) else None
        self.gestor = GestorReservas(llm_client=cliente_texto)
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
            self._economics_recorder = CallEconomicsRecorder(
                call_id=None,
                restaurant_id=Config.RESTAURANT_ID,
                model=Config.GEMINI_LIVE_MODEL,
                region=Config.GEMINI_LIVE_LOCATION,
            )
        
        system_instruction = crear_system_prompt(carta_md, horario_md)
        _bloque_telefono = (
            f"TELÉFONO DEL LLAMANTE (dato real del sistema telefónico): El cliente está llamando desde el número {_telefono_llamante}. "
            f"ÚSALO AUTOMÁTICAMENTE para la reserva sin preguntarle por su teléfono. Sin embargo, en el paso final de confirmación, DEBES recitar este número en voz alta para que el cliente lo verifique. Este dato es exclusivamente un NÚMERO DE TELÉFONO: nunca lo llames DNI, documento, identificación ni número de identidad."
            if _telefono_llamante
            else
            "TELÉFONO DEL LLAMANTE: El sistema no ha podido identificar el número de origen de esta llamada (figura como 'desconocido' o enmascarado). "
            "Deberás pedirle explícitamente un número de teléfono de contacto (9 dígitos), además de su nombre."
        )

        _bloque_transferencia = (
            """10. TRANSFERENCIA A UNA PERSONA REAL: Está ESTRICTAMENTE PROHIBIDO transferir porque no entiendas al cliente, porque la conversación sea difícil, por ruido, por falta de información o por iniciativa propia. Solo considera esta opción cuando el cliente pida expresamente hablar con una persona, camarero, encargado o humano. En ese caso, NO formules la pregunta por tu cuenta ni transfieras: llama primero a 'solicitar_confirmacion_transferencia' y formula únicamente el mensaje que devuelva. Espera el turno siguiente. Solo si ese turno es una afirmación clara, llama a 'transferir_a_camarero'. Si es negativo, ambiguo, ruido o cambia de asunto, no transfieras y continúa ayudando. No la ofrezcas proactivamente para reservas, consultas, modificaciones, cancelaciones, carta u horario."""
            if Config.TRANSFER_ENABLED
            else ""
        )

        _bloque_chatbot_whatsapp = (
            "- Si la herramienta confirma una reserva y devuelve comprobante con canal=WhatsApp, "
            "indica que el resguardo se ha enviado y añade exactamente que el cliente puede "
            "modificar o cancelar su reserva directamente desde WhatsApp respondiendo a ese mensaje."
            if Config.WHATSAPP_CHATBOT_ENABLED
            else ""
        )
        _bloque_modo_servicio = (
            "\n- MODO BASIC: no compruebes ni prometas disponibilidad real. "
            "Cuando confirmar_reserva devuelva estado=pendiente, explica que la solicitud se ha enviado al restaurante, "
            + (
                "que todavía no está confirmada y que recibirá la decisión posteriormente por el canal configurado. "
                if str(Config.MESSAGE_MODEL or '').lower() in {'sms', 'whatsapp'}
                else "que todavía no está confirmada y que el restaurante debe revisarla. No prometas ningún mensaje posterior. "
            )
            + "No menciones código, comprobante ni mensaje programado en ese momento. "
            "En este modo no puedes consultar, modificar ni cancelar reservas existentes; si lo solicitan, indica que debe gestionarlo el equipo del restaurante.\n"
            if Config.ALCHIFY_MODE == "basic" else ""
        )

        instruccion_saludo = (
            "El cliente acaba de llamar. Realiza tú el saludo inicial de forma espontánea, "
            "natural y cercana, adaptándolo al restaurante y al momento del día. Empieza a "
            "hablar de inmediato. Después continúa la conversación con naturalidad y no "
            "vuelvas a saludar."
            if self._saludo_dinamico else
            "La bienvenida ya ha sido reproducida. No vuelvas a saludar; responde de forma breve, natural y con una sola pregunta cada vez."
        )
        instrucciones_agente = f"""{system_instruction}

{instruccion_saludo}

Contexto telefónico:
- {_bloque_telefono}
- FORMATO DE HORA OBLIGATORIO: al hablar al cliente, TODAS las horas deben expresarse en formato coloquial español de 12 horas. Nunca pronuncies ni muestres `HH:MM`, horas de 24 horas ni expresiones como «veintitrés cuarenta y cinco», «veinte treinta» o «catorce horas». Esta regla también se aplica a horas que calcules a partir de una petición relativa («dentro de 13 minutos»), a horarios del restaurante y a cualquier respuesta que no proceda de una herramienta. Di, por ejemplo, «las once y cuarenta y cinco de la noche», «las ocho y media de la noche», «las dos de la tarde» o «medianoche».
- `hora` y `hora_local` son datos técnicos internos: está prohibido leerlos literalmente. Cuando exista `hora_para_voz`, usa exactamente ese texto; para alternativas usa `alternativas_para_voz` y no leas la lista técnica `alternativas`.
- Las zonas reservables son: {' o '.join(ubicacion['nombre'] for ubicacion in self.restaurant.locations)}.

Flujo seguro de reservas:
- Antes de llamar a comprobar_disponibilidad debes conocer, a partir de la conversación, fecha, hora, número de comensales y zona. Si falta cualquiera, pregunta por ese dato y espera la respuesta: no llames todavía a la herramienta.
- Coherencia temporal obligatoria: si el cliente expresa un día de la semana junto a un número de fecha, o mezcla referencias como «dentro de tres días» y «el viernes 22», verifica que todas señalan la misma fecha usando el reloj del sistema. Si hay cualquier contradicción, no elijas una fecha ni llames a comprobar_disponibilidad: pide una única aclaración, indicando las alternativas concretas. Al llamar a comprobar_disponibilidad, incluye siempre `dia_semana_indicado` y debe coincidir con la fecha ISO.
- Está prohibido completar esos cuatro campos con valores supuestos, habituales o de ejemplo. Una comida de empresa no implica 10 personas, ninguna petición implica las 20:00 y la primera zona de la lista nunca es una zona predeterminada. Aunque el cliente diga «comprueba la disponibilidad», pregunta primero todo lo que falte.
- Para preguntas de carta, horario, zonas o conversación general, responde directamente y de forma breve; no esperes una herramienta ni repitas la reserva.
- Si el cliente pregunta por la fecha, la hora actual, hoy o mañana, llama siempre a consultar_hora_actual antes de responder. Nunca calcules la hora por tu cuenta ni uses una hora interna del modelo.
- Cuando vayas a comprobar, preparar o confirmar una operación, llama primero a la herramienta y solo después habla. Si falta un dato, pregunta solo por ese dato y no supongas valores.
- Después de comprobar disponibilidad, pide el nombre si aún no lo ha dicho el cliente. Nunca inventes ni uses marcadores como «Cliente», «Usuario», «Titular» o «Anónimo»: si no conoces el nombre, pregunta únicamente «¿A nombre de quién?», espera su respuesta y solo entonces usa preparar_reserva. El teléfono del llamante sí es un dato real del sistema y se usa automáticamente. Presenta una sola vez los datos estructurados: usa hora_para_voz y lee telefono_para_voz con sus pausas. Pregunta si todo es correcto.
- Solo puedes presentar un resumen para confirmar si preparar_reserva devolvió exactamente estado=propuesta_preparada y su proposal_id. Si devuelve datos_pendientes_cliente, datos_incompletos, sin_disponibilidad o cualquier error, no inventes ni reutilices proposal_id: pregunta únicamente el dato indicado. Si confirmar_reserva devuelve propuesta_no_encontrada, no pidas otra confirmación; prepara una propuesta válida de nuevo.
- Para modificar o cancelar, consulta la reserva y usa la herramienta preparar correspondiente. Presenta íntegramente la propuesta y espera un turno nuevo del cliente.
- Solo ante una aceptación clara usa confirmar_reserva, confirmar_modificacion o confirmar_cancelacion con el proposal_id recibido. Una pregunta sobre carta, horario o zona no es una corrección: respóndela y conserva la propuesta. Ante una corrección real de los datos, prepara una propuesta nueva.
- Si el cliente dice claramente que ya no quiere continuar la gestión, usa abandonar_gestion_reserva. No la uses ante silencio, ruido o una petición de repetición.
- Las herramientas devuelven hechos y estados, no frases obligatorias: decide tú una respuesta corta y fiel a esos datos.
- Si comprobar_disponibilidad devuelve estado=fecha_ambigua, no hables de cierre ni disponibilidad: pide al cliente que aclare la fecha usando `fecha_solicitada`, `dia_semana_indicado` y `dia_semana_calculado`. Si devuelve fecha_invalida, al mencionar el día usa exclusivamente `dia_semana_calculado`, nunca un día de la semana recordado de la conversación.
- Una operación solo terminó si la herramienta confirmar correspondiente devuelve exito=true. Si devuelve `comprobante` y `canal`, indica únicamente que el comprobante quedó programado por ese canal y despídete. Si no devuelve esos campos, confirma únicamente que la operación se completó y despídete, sin mencionar mensajes ni resguardos.
{_bloque_chatbot_whatsapp}
{_bloque_modo_servicio}
- Nunca llames teléfono a un DNI o documento. No afirmes que un mensaje fue entregado, solo que quedó programado.
{_bloque_transferencia}
{recordatorio_estilo_live()}
"""

        system_instruction = instrucciones_agente
        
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
        )

    def adjuntar_stream(self, ws, stream_sid, telefono=None):
        """Entrega a Twilio la misma sesión Live preparada durante el ringing."""
        self.ws = ws
        self.stream_sid = stream_sid
        if telefono:
            self.telefono = telefono
        self._mark_nombre = f"assistant-fin-{stream_sid}"
        self._stream_adjuntado_en = time.monotonic()
        self._stream_adjuntado.set()

    def _configurar_economia(self, llamada_id: int, call_sid: str | None = None) -> None:
        """Activa la captura económica una vez existe la fila de llamada."""
        self.llamada_id = int(llamada_id)
        if call_sid:
            self.call_sid = call_sid
        recorder = self._economics_recorder
        if recorder is None:
            recorder = CallEconomicsRecorder(
                call_id=self.llamada_id,
                restaurant_id=Config.RESTAURANT_ID,
                model=Config.GEMINI_LIVE_MODEL,
                region=Config.GEMINI_LIVE_LOCATION,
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
        if not self._escuchando_usuario:
            if getattr(self, "_estado_audio", "PROCESSING") == "PLAYING":
                if getattr(self, "_descarte_cliente_iniciado_en", None) is None:
                    self._descarte_cliente_iniciado_en = time.monotonic()
                    self._descarte_cliente_iniciado_utc = datetime.now(timezone.utc)
                self._descarte_cliente_ultimo_en = time.monotonic()
                self._descarte_cliente_ultimo_utc = datetime.now(timezone.utc)
                self._frames_cliente_descartados = getattr(self, "_frames_cliente_descartados", 0) + 1
            return
        if not self._voz_detectada_en_turno:
            if es_silencio_mulaw(datos_mulaw):
                self._frames_audio_activo_consecutivos = 0
            else:
                self._frames_audio_activo_consecutivos += 1
                # Tres frames de 20 ms filtran un chasquido aislado, pero
                # cancelan la espera mucho antes que el VAD remoto.
                if self._frames_audio_activo_consecutivos >= 3:
                    self._iniciar_actividad_audio_cliente("audio de Twilio")
        pcm_16k = self._codec_entrada.convertir(datos_mulaw)
        if pcm_16k:
            self._entrada.put_nowait(pcm_16k)

    def _vaciar_entrada(self):
        """Descarta audio recibido fuera de la ventana de escucha."""
        while True:
            try:
                self._entrada.get_nowait()
            except asyncio.QueueEmpty:
                return

    def _bloquear_escucha_usuario(self, estado="PROCESSING"):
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
            or not self._escuchando_usuario
            or turno_escucha != self._turno_escucha
            or self._cuelgue_pendiente
            or self._live_session is None
        ):
            return
        self.log(f"[LIVE] {motivo}; solicitando repetición.")
        # Cualquier final que llegue después pertenece al turno que acabamos
        # de cerrar. No se vuelve a aceptar hasta que Gemini señale voz nueva.
        self._ignorar_transcripciones_hasta_nueva_voz = True
        self._bloquear_escucha_usuario("PROCESSING")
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

    async def _reintentar_si_audio_incomprensible(self, turno_escucha):
        """Interviene si hay señal de voz pero Gemini no obtiene texto."""
        try:
            await asyncio.sleep(Config.LIVE_UNINTELLIGIBLE_TIMEOUT_SECONDS)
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
            self._bloquear_escucha_usuario("PROCESSING")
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
        self._estado_audio = "LISTENING"
        self._turno_escucha += 1
        self._voz_detectada_en_turno = False
        self._texto_detectado_en_turno = False
        self._frames_audio_activo_consecutivos = 0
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
        self.activo = False
        self._entrada.put_nowait(_FIN)

    async def _fuente_audio(self):
        while self.activo:
            item = await self._entrada.get()
            if item is _FIN:
                return
            if not self._escuchando_usuario:
                # Nunca reenviar audio que haya llegado mientras hablaba el asistente.
                continue
            yield item

    async def _enviar_json(self, datos):
        await self._stream_adjuntado.wait()
        async with self._send_lock:
            await self.ws.send_text(json.dumps(datos))

    def _encolar_frame(self, frame):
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

    async def _guardar_reserva_historial(self, reserva_id: int | None, codigo: str | None):
        if self.historial is None or self.llamada_id is None:
            return
        if reserva_id is None and not codigo:
            return
        try:
            await asyncio.to_thread(
                self.historial.guardar_reserva,
                self.llamada_id,
                reserva_id,
                codigo,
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
                ZoneInfo(Config.RESTAURANT_TIMEZONE)
            ).strftime("%H:%M:%S")
            self._log_conversacion.append(f"[{marca_tiempo}] {emisor}: {texto_limpio}")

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
        if self._historial_estado == "en_curso":
            self._historial_estado = (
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
        # En cuanto empieza la respuesta, cerrar la entrada y descartar tanto
        # frames nuevos como cualquier resto pendiente del turno anterior.
        self._bloquear_escucha_usuario("PLAYING")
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
        self._timeout_audio_incomprensible_task = asyncio.create_task(
            self._reintentar_si_audio_incomprensible(turno)
        )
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
        if not texto_limpio or not self._escuchando_usuario:
            return
        if self._ignorar_transcripciones_hasta_nueva_voz:
            self.log("[LIVE] Transcripción tardía de un turno cerrado descartada.")
            return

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
            # Cierra el turno en cuanto Gemini reconoce la frase final. Antes
            # se hacía al llegar el primer audio de respuesta: durante esa
            # ventana podían colarse frames del siguiente comentario del
            # cliente y truncar la confirmación que empezaba a reproducirse.
            self._bloquear_escucha_usuario("PROCESSING")
            self._turno_iniciado_en = time.monotonic()
            self.orchestrator.registrar_turno_cliente(texto_limpio)
            if self.orchestrator.debe_retener_audio_proximo_turno():
                self.live.retener_siguiente_respuesta_para_herramienta()
            self.log(f"[LIVE] Usuario: {texto_limpio!r}")
            self._registrar_linea_conversacion("Cliente", texto_limpio)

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
        self.log(f"[LIVE] Herramienta {function_call.name} ejecutada. Resultado: {resultado}")
        self._estado_audio = "PROCESSING"
        self._tool_response_at = time.monotonic()

        codigo = None
        reserva_id = None
        if isinstance(resultado, dict):
            codigo = resultado.get("codigo") or resultado.get("nuevo_codigo")
            reserva_id = resultado.get("reserva_id")
            reserva = resultado.get("reserva")
            if isinstance(reserva, dict):
                reserva_id = reserva_id or reserva.get("id")
                codigo = codigo or reserva.get("codigo_confirmacion") or reserva.get("codigo")
        if reserva_id is not None or codigo:
            await self._guardar_reserva_historial(
                int(reserva_id) if reserva_id is not None else None,
                str(codigo) if codigo else None,
            )
        
        if function_call.name in (
            "crear_reserva", "modificar_reserva", "cancelar_reserva",
            "confirmar_reserva", "confirmar_modificacion", "confirmar_cancelacion",
        ) and resultado.get("exito"):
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
            self._transferida_a = Config.TRANSFER_PHONE_NUMBER
        else:
            self._historial_estado = "completada"

        self.log("[LIVE] Cerrando llamada.")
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
                self.log(f"[LIVE] Error en envío a Twilio: {e}")
                break

    async def ejecutar(self):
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
                self._estado_audio = "PLAYING"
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
                    self._economics_session_index = reconexiones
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
                        if not self.prewarm_ready_event.is_set():
                            self.prewarm_ready_event.set()
                            self.log(
                                "[LATENCIA] /voice -> Gemini conectado: "
                                f"{time.monotonic() - self._prewarm_iniciado_en:.2f}s"
                            )
                        if reconexiones:
                            self._bloquear_escucha_usuario("PROCESSING")
                            self.log(
                                "[LIVE] Sesión de Gemini Live recuperada; "
                                "solicitando repetir la intervención interrumpida."
                            )
                            contexto_recuperacion = (
                                "Conserva todo el contexto anterior."
                                if session_handle
                                else (
                                    "La sesión anterior no entregó un identificador reanudable. "
                                    "Este es el diálogo previo, solo como contexto:\n"
                                    f"{self.obtener_log_conversacion()}"
                                )
                            )
                            await session.send_realtime_input(
                                text=(
                                    "La conexión de audio se ha interrumpido brevemente y puede faltar "
                                    f"parte de la última respuesta del cliente. {contexto_recuperacion} "
                                    "Di exactamente: 'Perdona, se ha cortado un momento. "
                                    "¿Puedes repetirme lo último, por favor?' No supongas ningún dato."
                                )
                            )
                        elif frames_saludo:
                            self.log("[LIVE] Sesión de Gemini Live conectada. Escuchando flujo de audio del usuario...")
                        else:
                            self.log("[LIVE] Solicitando saludo inicial al modelo Gemini Live...")
                            await session.send_realtime_input(
                                text=(
                                    "El cliente acaba de llamar. Inicia ahora la conversación con "
                                    "un saludo breve, espontáneo y natural, adecuado al restaurante "
                                    "y al momento del día. Improvisa el saludo: no leas ni reproduzcas "
                                    "una frase prefijada."
                                )
                            )

                        tarea_envio = asyncio.create_task(
                            self.live.enviar_audio(session, self._fuente_audio(), 16000)
                        )
                        tarea_recepcion = asyncio.create_task(
                            self.live.recibir(
                                session,
                                on_audio=self._on_audio,
                                on_interrupted=self._on_interrupted,
                                on_input_activity=self._on_input_activity,
                                on_input_transcription=self._on_input_transcription,
                                on_output_transcription=self._on_output_transcription,
                                on_turn_complete=self._on_turn_complete,
                                on_tool_response=self._on_tool_response,
                                on_usage_metadata=self._on_usage_metadata,
                            )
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
                    break
                except Exception as error:
                    session_handle = self.live.session_handle
                    if (
                        reconexiones >= _MAX_RECONEXIONES_LIVE
                        or not self.activo
                        or self._cuelgue_pendiente
                        or not _es_cierre_live_recuperable(error)
                    ):
                        raise
                    reconexiones += 1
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
            self._historial_estado = "error"
            codigo, motivo = _detalle_cierre_live(e)
            self.log(
                "[LIVE] Excepción en bucle principal: "
                f"tipo={type(e).__name__}, código={codigo}, "
                f"motivo={motivo or str(e)!r}."
            )
        finally:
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
            controlador._historial_estado = "error"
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
                        controlador._historial_estado = "abandonada"
                        tarea_ejecucion.cancel()
                        await asyncio.gather(tarea_ejecucion, return_exceptions=True)
                    except Exception:
                        controlador._historial_estado = "error"
            log_real = obtener_log_crudo(call_logger) if call_logger else None
            await controlador.finalizar_historial(
                log_crudo=controlador.obtener_log_conversacion(),
                log_real=log_real,
            )
        if call_logger:
            close_call_logger(call_logger)
