"""Controlador asíncrono de Twilio Media Streams para Gemini Live."""

import asyncio
import base64
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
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
from .logger import close_call_logger, get_call_logger, obtener_log_crudo


_FIN = object()
_MARCA_FIN = object()
_MARCA_REANUDAR_ESCUCHA = object()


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

        self.gestor = GestorReservas(llm_client=cliente_texto)
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor,
            logger=logger,
        )
        
        system_instruction = crear_system_prompt(carta_md, horario_md)
        es_whatsapp = Config.MESSAGE_MODEL.lower() == "whatsapp"

        # Normalizar el teléfono del llamante: quitar prefijo +34 y dejar solo 9 dígitos si es posible
        _tel_raw = str(telefono or "").strip()
        _tel_limpio = _tel_raw.replace("+34", "").replace("+", "").replace(" ", "").replace("-", "")
        _telefono_llamante = _tel_limpio if (_tel_limpio.isdigit() and len(_tel_limpio) >= 9) else None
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

        instrucciones_agente = f"""{system_instruction}

La bienvenida ya ha sido reproducida. No vuelvas a saludar; responde de forma breve, natural y con una sola pregunta cada vez.

Contexto telefónico:
- {_bloque_telefono}
- `hora` es un dato técnico: nunca lo leas literalmente. Cuando una herramienta devuelva `hora_para_voz`, usa exactamente ese texto al hablar.
- Las zonas reservables son: {' o '.join(ubicacion['nombre'] for ubicacion in self.restaurant.locations)}.

Flujo seguro de reservas:
- Recopila fecha, hora, comensales y zona antes de comprobar disponibilidad. No invoques herramientas con datos ausentes ni inventados.
- Para preguntas de carta, horario, zonas o conversación general, responde directamente y de forma breve; no esperes una herramienta ni repitas la reserva.
- Si el cliente pregunta por la fecha, la hora actual, hoy o mañana, llama siempre a consultar_hora_actual antes de responder. Nunca calcules la hora por tu cuenta ni uses una hora interna del modelo.
- Cuando vayas a comprobar, preparar o confirmar una operación, llama primero a la herramienta y solo después habla. Si falta un dato, pregunta solo por ese dato y no supongas valores.
- Después de comprobar disponibilidad, recopila nombre y teléfono y usa preparar_reserva. Presenta una sola vez los datos estructurados: usa hora_para_voz y lee telefono_para_voz con sus pausas. Pregunta si todo es correcto.
- Solo puedes presentar un resumen para confirmar si preparar_reserva devolvió exactamente estado=propuesta_preparada y su proposal_id. Si devuelve datos_pendientes_cliente, datos_incompletos, sin_disponibilidad o cualquier error, no inventes ni reutilices proposal_id: pregunta únicamente el dato indicado. Si confirmar_reserva devuelve propuesta_no_encontrada, no pidas otra confirmación; prepara una propuesta válida de nuevo.
- Para modificar o cancelar, consulta la reserva y usa la herramienta preparar correspondiente. Presenta íntegramente la propuesta y espera un turno nuevo del cliente.
- Solo ante una aceptación clara usa confirmar_reserva, confirmar_modificacion o confirmar_cancelacion con el proposal_id recibido. Una pregunta sobre carta, horario o zona no es una corrección: respóndela y conserva la propuesta. Ante una corrección real de los datos, prepara una propuesta nueva.
- Si el cliente dice claramente que ya no quiere continuar la gestión, usa abandonar_gestion_reserva. No la uses ante silencio, ruido o una petición de repetición.
- Las herramientas devuelven hechos y estados, no frases obligatorias: decide tú una respuesta corta y fiel a esos datos.
- Una operación solo terminó si la herramienta confirmar correspondiente devuelve exito=true. En ese caso indica únicamente que el comprobante quedó programado por el canal devuelto y despídete.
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
        self._escuchando_usuario = False
        self._estado_audio = estado
        self._vaciar_entrada()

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
        self._registrar_audio_cliente_descartado()
        self._vaciar_entrada()
        self._escuchando_usuario = True
        self._estado_audio = "LISTENING"
        self.log("[LIVE] Audio de cliente habilitado tras finalizar la locución del asistente.")

    def detener(self):
        if not self.activo:
            return
        self._registrar_audio_cliente_descartado()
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
            )
        except Exception as error:
            self.log(f"[HISTORIAL] No se pudo cerrar la llamada: {error}")

    async def _on_audio(self, pcm_24k):
        # En cuanto empieza la respuesta, cerrar la entrada y descartar tanto
        # frames nuevos como cualquier resto pendiente del turno anterior.
        self._bloquear_escucha_usuario("PLAYING")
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

    async def _on_input_transcription(self, texto, final):
        if final and texto.strip():
            # Cierra el turno en cuanto Gemini reconoce la frase final. Antes
            # se hacía al llegar el primer audio de respuesta: durante esa
            # ventana podían colarse frames del siguiente comentario del
            # cliente y truncar la confirmación que empezaba a reproducirse.
            self._bloquear_escucha_usuario("PROCESSING")
            self._turno_iniciado_en = time.monotonic()
            self.orchestrator.registrar_turno_cliente(texto)
            if self.orchestrator.debe_retener_audio_proximo_turno():
                self.live.retener_siguiente_respuesta_para_herramienta()
            self.log(f"[LIVE] Usuario: {texto.strip()!r}")
            self._registrar_linea_conversacion("Cliente", texto)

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
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.log(f"[LIVE] Error en envío a Twilio: {e}")
                break

    async def ejecutar(self):
        self.log("[LIVE] Iniciando sesión.")

        task_twilio = asyncio.create_task(self._enviar_audio_twilio())
        try:
            frames_saludo = cargar_saludo_mulaw(Config.LIVE_VOICE_NAME)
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

            async with self.live.conectar() as session:
                if frames_saludo:
                    self.log("[LIVE] Sesión de Gemini Live conectada. Escuchando flujo de audio del usuario...")
                else:
                    self.log("[LIVE] Solicitando saludo inicial al modelo Gemini Live...")
                    await session.send_realtime_input(
                        text=f"El cliente acaba de responder la llamada. Salúdalo de inmediato con un tono cercano diciendo exactamente esta frase: '{self.restaurant.initial_greeting}'"
                    )
                
                await asyncio.gather(
                    self.live.enviar_audio(session, self._fuente_audio(), 16000),
                    self.live.recibir(
                        session,
                        on_audio=self._on_audio,
                        on_interrupted=self._on_interrupted,
                        on_input_transcription=self._on_input_transcription,
                        on_output_transcription=self._on_output_transcription,
                        on_turn_complete=self._on_turn_complete,
                        on_tool_response=self._on_tool_response,
                    ),
                )
        except Exception as e:
            self._historial_estado = "error"
            self.log(f"[LIVE] Excepción en bucle principal: {e}")
        finally:
            self.detener()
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


async def gestionar_media_live(ws, cliente_texto, carta_md, horario_md, logger=print):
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
                
                controlador = ControladorTelefoniaLive(
                    ws,
                    stream_sid,
                    telefono,
                    cliente_texto,
                    carta_md,
                    horario_md,
                    logger=logger,
                    historial=historial,
                    llamada_id=llamada_id,
                    call_sid=call_sid,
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
