"""Adaptador asíncrono sobre una sesión del SDK de Gemini Live."""

import inspect
import json
import logging
import time

from google.genai import types

from .audio import crear_blob_pcm
from .response_policy import correction_after_tool_failure, public_tool_payload
from .response_wait import LiveToolLoopError


logger = logging.getLogger(__name__)


AUDIO_STREAM_START = object()
AUDIO_STREAM_END = object()


async def _invocar(callback, *args, **kwargs):
    if callback is None:
        return None
    resultado = callback(*args, **kwargs)
    if inspect.isawaitable(resultado):
        return await resultado
    return resultado


class GeminiLiveSession:
    """Traduce mensajes del SDK a eventos simples del dominio de voz."""

    def __init__(
        self,
        cliente,
        model,
        config,
        orchestrator=None,
        require_tool_before_audio=False,
        output_correction=None,
        input_context=None,
        initial_input_context=None,
        event_callback=None,
    ):
        self.cliente = cliente
        self.model = model
        self.config = config
        self.orchestrator = orchestrator
        self.session_handle = None
        self.require_tool_before_audio = require_tool_before_audio
        self.output_correction = output_correction
        self.input_context = input_context
        self._last_input_context = initial_input_context
        self.event_callback = event_callback
        self.allow_mutations = True
        self._first_audio_received = False
        self._audio_authorized = not require_tool_before_audio
        self._retener_audio_hasta_herramienta = False
        self._audio_retenido = []
        self._descartar_audio_hasta_fin_turno = False
        self._respuesta_correctiva_pendiente = None
        self._turno_tuvo_audio_audible = False
        self._respuesta_audible_completada = False
        self._transcripcion_entrada_pendiente = []
        self._transcripcion_salida_pendiente = False
        self._respuesta_sin_transcripcion = None
        self._fallos_herramientas = {}

    def reset_for_recovery(self):
        """Vacía el estado de transporte conservando herramientas y dominio de la llamada."""
        self.__init__(self.cliente, self.model, self.config, orchestrator=self.orchestrator,
                      require_tool_before_audio=self.require_tool_before_audio,
                      output_correction=self.output_correction, input_context=self.input_context,
                      initial_input_context=self._last_input_context, event_callback=self.event_callback)
        self.allow_mutations = False

    @staticmethod
    def _correccion_herramienta_fallida(nombre, respuesta):
        return correction_after_tool_failure(nombre, respuesta)

    def retener_siguiente_respuesta_para_herramienta(self):
        """Evita una locución previa cuando un turno de reserva invoca tools.

        Sólo se activa para reservas desde el controlador telefónico. Para un
        turno normal sin tool, el audio retenido se libera al terminar el
        turno, conservando la baja latencia habitual fuera de reservas.
        """
        self._retener_audio_hasta_herramienta = True
        self._audio_retenido.clear()

    def iniciar_respuesta_interna(self):
        """Abre una locución solicitada por el backend sin un nuevo audio cliente."""
        self._turno_tuvo_audio_audible = False
        self._respuesta_audible_completada = False
        self._respuesta_sin_transcripcion = None
        self._first_audio_received = False

    def _comprobar_progreso_herramienta(self, llamada, respuesta):
        """Los reintentos idénticos no deben consumir todo el turno en silencio."""
        if not isinstance(respuesta, dict):
            return
        if respuesta.get("exito") is True:
            self._fallos_herramientas.clear()
            return
        if respuesta.get("exito") is not False and not self._correccion_herramienta_fallida(llamada.name, respuesta):
            return
        clave = (llamada.name, json.dumps(llamada.args or {}, sort_keys=True, ensure_ascii=True), respuesta.get("estado"))
        intentos = self._fallos_herramientas.get(clave, 0) + 1
        self._fallos_herramientas[clave] = intentos
        if intentos >= 3:
            # El supervisor usa el mismo único intento de recuperación que para
            # un timeout, sin reanudar la generación que ha quedado en bucle.
            raise LiveToolLoopError(f"Herramienta {llamada.name} repetida sin progreso")

    def esperar_respuesta_cliente(self):
        """Mantiene cerrada la salida hasta reconocer un nuevo turno cliente."""
        self._turno_tuvo_audio_audible = False
        self._respuesta_audible_completada = True
        self._respuesta_sin_transcripcion = None
        self._first_audio_received = False

    async def descartar_respuesta_sin_transcripcion(self, session):
        """Rechaza tools retenidas sin ejecutar efectos ni perder sus ids."""
        pendientes = self._respuesta_sin_transcripcion or []
        self._respuesta_sin_transcripcion = None
        for pendiente in pendientes:
            if pendiente.tool_call is not None:
                await self.procesar_mensaje(session, pendiente)

    def sustituir_siguiente_respuesta(self, instruccion):
        """Descarta una generación no fiable y solicita una locución segura."""
        self._audio_retenido.clear()
        self._retener_audio_hasta_herramienta = False
        self._descartar_audio_hasta_fin_turno = True
        self._respuesta_correctiva_pendiente = str(instruccion or "").strip() or None

    @staticmethod
    def _respuesta_visible_para_modelo(function_call, respuesta):
        """Oculta secretos operativos que el modelo no necesita pronunciar."""
        payload = public_tool_payload(function_call.name, respuesta.response)
        if payload is not respuesta.response:
            return type(respuesta)(
                id=respuesta.id,
                name=respuesta.name,
                response=payload,
            )
        return respuesta

    def conectar(self, session_handle=None):
        """Abre una sesión nueva o reanuda la última sesión conocida."""
        if self.config.session_resumption is not None:
            self.config.session_resumption.handle = session_handle
        return self.cliente.aio.live.connect(model=self.model, config=self.config)

    async def enviar_audio(self, session, fuente_audio, sample_rate):
        """Envía un iterador asíncrono de PCM16 a la sesión abierta."""
        async for pcm_bytes in fuente_audio:
            if pcm_bytes is AUDIO_STREAM_START:
                self._respuesta_sin_transcripcion = None
                await session.send_realtime_input(
                    activity_start=types.ActivityStart()
                )
                logger.info("[LIVE] activity_start enviado realmente a Gemini.")
            elif pcm_bytes is AUDIO_STREAM_END:
                if self._respuesta_audible_completada:
                    self._respuesta_sin_transcripcion = []
                if self.input_context is not None:
                    context = self.input_context()
                    if context != self._last_input_context:
                        await session.send_realtime_input(text=f"[ACTUALIZACIÓN DE CONTEXTO INTERNO]\n{context}")
                        self._last_input_context = context
                await session.send_realtime_input(
                    activity_end=types.ActivityEnd()
                )
                logger.info("[LIVE] activity_end enviado realmente a Gemini.")
            elif pcm_bytes:
                await session.send_realtime_input(
                    audio=crear_blob_pcm(pcm_bytes, sample_rate),
                )

    async def _finalizar_transcripcion_entrada(self, callback):
        if not self._transcripcion_entrada_pendiente:
            return
        texto = "".join(self._transcripcion_entrada_pendiente).strip()
        self._transcripcion_entrada_pendiente.clear()
        if texto:
            aceptada = await _invocar(callback, texto, True)
            if aceptada is not False:
                self._fallos_herramientas.clear()
                self._turno_tuvo_audio_audible = False
                self._respuesta_audible_completada = False

    def _acumular_transcripcion_entrada(self, fragmento):
        """Une deltas y revisiones acumulativas sin duplicar palabras."""
        nuevo = str(fragmento or "")
        if not nuevo:
            return
        actual = "".join(self._transcripcion_entrada_pendiente)
        if not actual:
            fusionado = nuevo
        elif nuevo.startswith(actual):
            fusionado = nuevo
        elif actual.startswith(nuevo) or actual.endswith(nuevo):
            fusionado = actual
        else:
            solape = next(
                (
                    longitud
                    for longitud in range(min(len(actual), len(nuevo)), 0, -1)
                    if actual.endswith(nuevo[:longitud])
                ),
                0,
            )
            fusionado = actual + nuevo[solape:]
        self._transcripcion_entrada_pendiente[:] = [fusionado]

    async def _finalizar_transcripcion_salida(self, callback):
        if not self._transcripcion_salida_pendiente:
            return
        self._transcripcion_salida_pendiente = False
        await _invocar(callback, "", True)

    async def procesar_mensaje(
        self,
        session,
        mensaje,
        on_audio=None,
        on_interrupted=None,
        on_input_activity=None,
        on_input_transcription=None,
        on_output_transcription=None,
        on_turn_complete=None,
        on_tool_response=None,
        on_usage_metadata=None,
        on_input_unrecognized=None,
    ):
        """Procesa un mensaje del servidor respetando interrupciones y tool calls."""
        actualizacion = mensaje.session_resumption_update
        if actualizacion is not None and actualizacion.new_handle:
            self.session_handle = actualizacion.new_handle
        usage_metadata = getattr(mensaje, "usage_metadata", None)
        if usage_metadata is not None:
            await _invocar(on_usage_metadata, mensaje)
        actividad = mensaje.voice_activity
        if actividad is not None:
            tipo_actividad = getattr(actividad.voice_activity_type, "value", actividad.voice_activity_type)
            if tipo_actividad == "ACTIVITY_START":
                self._audio_authorized = not self.require_tool_before_audio
                await _invocar(on_input_activity, "start")
            elif tipo_actividad == "ACTIVITY_END":
                await self._finalizar_transcripcion_entrada(on_input_transcription)
                await _invocar(on_input_activity, "end")

        senal_vad = mensaje.voice_activity_detection_signal
        if senal_vad is not None:
            tipo_senal = getattr(senal_vad.vad_signal_type, "value", senal_vad.vad_signal_type)
            if tipo_senal == "VAD_SIGNAL_TYPE_SOS":
                self._audio_authorized = not self.require_tool_before_audio
                await _invocar(on_input_activity, "start")
            elif tipo_senal == "VAD_SIGNAL_TYPE_EOS":
                await self._finalizar_transcripcion_entrada(on_input_transcription)
                await _invocar(on_input_activity, "end")

        contenido = mensaje.server_content
        if contenido is not None and contenido.model_turn is not None and not self._first_audio_received:
            if any(p.inline_data is not None and p.inline_data.data for p in contenido.model_turn.parts or []):
                self._first_audio_received = True
                await _invocar(self.event_callback, "provider_first_audio")
        if contenido is not None:
            if contenido.interrupted:
                self._audio_authorized = not self.require_tool_before_audio
                await _invocar(on_interrupted)

            if contenido.input_transcription is not None:
                transcripcion = contenido.input_transcription
                if transcripcion.text:
                    self._audio_authorized = not self.require_tool_before_audio
                final = transcripcion.finished is True
                if final and transcripcion.text:
                    self._transcripcion_entrada_pendiente.clear()
                elif transcripcion.text:
                    self._acumular_transcripcion_entrada(transcripcion.text)
                aceptada = await _invocar(
                    on_input_transcription,
                    transcripcion.text or "",
                    final,
                )
                if aceptada is False and transcripcion.text:
                    self._transcripcion_entrada_pendiente.clear()
                elif aceptada is not False and final and (transcripcion.text or "").strip():
                    self._fallos_herramientas.clear()
                    self._turno_tuvo_audio_audible = False
                    self._respuesta_audible_completada = False

        cierre_retenido = any(
            p.server_content is not None and p.server_content.turn_complete
            for p in self._respuesta_sin_transcripcion or []
        )
        if mensaje.tool_call is not None or cierre_retenido or (
            contenido is not None and (
                contenido.output_transcription is not None
                or contenido.model_turn is not None
                or contenido.turn_complete
            )
        ):
            await self._finalizar_transcripcion_entrada(on_input_transcription)
        if not self._respuesta_audible_completada and self._respuesta_sin_transcripcion:
            pendientes = self._respuesta_sin_transcripcion
            self._respuesta_sin_transcripcion = None
            for pendiente in pendientes:
                await self.procesar_mensaje(
                    session, pendiente,
                    on_audio=on_audio,
                    on_input_transcription=on_input_transcription,
                    on_output_transcription=on_output_transcription,
                    on_turn_complete=on_turn_complete,
                    on_tool_response=on_tool_response,
                    on_input_unrecognized=on_input_unrecognized,
                )

        if self._respuesta_audible_completada and self._respuesta_sin_transcripcion is not None:
            # turn_complete puede preceder al final de entrada. Conservamos
            # también el cierre y las tools hasta validar texto o pedir repetir.
            if mensaje.tool_call is not None or (contenido is not None and (
                contenido.output_transcription is not None
                or contenido.model_turn is not None
                or contenido.turn_complete
            )):
                pendientes = self._respuesta_sin_transcripcion
                cierre_nuevo = contenido is not None and contenido.turn_complete and not cierre_retenido
                primera_tool = mensaje.tool_call is not None and not any(p.tool_call is not None for p in pendientes)
                pendientes.append(types.LiveServerMessage(
                    server_content=types.LiveServerContent(
                        output_transcription=contenido.output_transcription,
                        model_turn=contenido.model_turn,
                        turn_complete=contenido.turn_complete,
                    ) if contenido is not None else None,
                    tool_call=mensaje.tool_call,
                ))
                # Una tool también necesita resolver la entrada antes de
                # contestar al SDK; no se ejecuta mientras falte texto válido.
                if cierre_nuevo or primera_tool:
                    await _invocar(on_input_unrecognized)
                return

        if contenido is not None:
            if contenido.output_transcription is not None or contenido.model_turn is not None:
                if self._respuesta_audible_completada:
                    contenido = types.LiveServerContent(turn_complete=contenido.turn_complete)

            if contenido.output_transcription is not None:
                transcripcion = contenido.output_transcription
                correccion_salida = (
                    self.output_correction(transcripcion.text)
                    if transcripcion.text and self.output_correction is not None
                    else None
                )
                if correccion_salida:
                    self.sustituir_siguiente_respuesta(correccion_salida)
                if (
                    not self._descartar_audio_hasta_fin_turno
                    and not self._respuesta_audible_completada
                ):
                    final = transcripcion.finished is True
                    if final:
                        self._transcripcion_salida_pendiente = False
                    elif transcripcion.text:
                        self._transcripcion_salida_pendiente = True
                    await _invocar(
                        on_output_transcription,
                        transcripcion.text or "",
                        final,
                    )

            if contenido.model_turn is not None:
                for parte in contenido.model_turn.parts or []:
                    inline_data = parte.inline_data
                    if (
                        inline_data is not None
                        and inline_data.data
                        and self._audio_authorized
                        and not self._descartar_audio_hasta_fin_turno
                        and not self._respuesta_audible_completada
                    ):
                        if self._retener_audio_hasta_herramienta:
                            self._audio_retenido.append(inline_data.data)
                        else:
                            await _invocar(on_audio, inline_data.data)
                            self._turno_tuvo_audio_audible = True

            if contenido.turn_complete:
                if self._descartar_audio_hasta_fin_turno:
                    # Una herramienta crítica rechazó la operación. Nada de
                    # ese turno llega al cliente; iniciamos otro con una
                    # respuesta segura basada en el estado real.
                    correccion = self._respuesta_correctiva_pendiente
                    self._transcripcion_salida_pendiente = False
                    self._audio_retenido.clear()
                    self._retener_audio_hasta_herramienta = False
                    self._descartar_audio_hasta_fin_turno = False
                    self._respuesta_correctiva_pendiente = None
                    if correccion:
                        self.iniciar_respuesta_interna()
                        await session.send_realtime_input(text=correccion)
                    return
                await self._finalizar_transcripcion_salida(on_output_transcription)
                if self._retener_audio_hasta_herramienta:
                    for audio in self._audio_retenido:
                        await _invocar(on_audio, audio)
                        self._turno_tuvo_audio_audible = True
                    self._audio_retenido.clear()
                    self._retener_audio_hasta_herramienta = False
                # Un turn_complete sin audio pertenece normalmente a una
                # function call interna y no debe reabrir el micrófono. Tras
                # una locución, se ignoran generaciones adicionales hasta la
                # siguiente transcripción final del cliente.
                if self._turno_tuvo_audio_audible and not self._respuesta_audible_completada:
                    self._respuesta_audible_completada = True
                    self._turno_tuvo_audio_audible = False
                    await _invocar(on_turn_complete)

        if mensaje.tool_call is not None:
            if self.orchestrator is None:
                raise RuntimeError("La sesión recibió una tool call sin orquestador")
            respuestas_modelo = []
            # En un turno de reserva protegido, la locución posterior al
            # resultado también se retiene hasta ``turn_complete``. Gemini
            # puede encadenar tools; reproducir entre ellas dejaba frases a
            # medias cuando llegaba la siguiente comprobación.
            retener_respuesta_posterior = self._retener_audio_hasta_herramienta
            for function_call in mensaje.tool_call.function_calls or []:
                if not self.allow_mutations and function_call.name not in {
                    "consultar_carta_pedidos", "consultar_hora_actual", "consultar_reserva",
                    "comprobar_disponibilidad", "validar_fecha_hora_reserva",
                }:
                    respuestas_modelo.append(types.FunctionResponse(
                        id=function_call.id, name=function_call.name,
                        response={"exito": False, "estado": "recuperacion_sin_turno_cliente"},
                    ))
                    continue
                if self._respuesta_audible_completada:
                    # Responder al id mantiene el protocolo sin ejecutar una
                    # operación basada en ruido o en el turno anterior.
                    respuestas_modelo.append(types.FunctionResponse(
                        id=function_call.id,
                        name=function_call.name,
                        response={"exito": False, "estado": "sin_transcripcion_cliente"},
                    ))
                    logger.warning("[LIVE] Herramienta descartada sin nueva transcripción: %s", function_call.name)
                    continue
                # El modelo ya pudo haber generado audio antes de pedir la
                # herramienta. En un turno protegido nunca debe llegar al
                # cliente ni competir con la respuesta posterior al resultado.
                self._audio_retenido.clear()
                self._retener_audio_hasta_herramienta = False
                started = time.monotonic()
                await _invocar(self.event_callback, "tool_execution_started", tool=function_call.name)
                try:
                    respuesta = await self.orchestrator.procesar_function_call(function_call)
                    self._comprobar_progreso_herramienta(function_call, respuesta.response)
                    respuestas_modelo.append(
                        self._respuesta_visible_para_modelo(function_call, respuesta)
                    )
                    correccion = self._correccion_herramienta_fallida(
                        function_call.name,
                        respuesta.response,
                    )
                    if correccion:
                        self._descartar_audio_hasta_fin_turno = True
                        self._respuesta_correctiva_pendiente = correccion
                    self._audio_authorized = True
                    await _invocar(on_tool_response, function_call, respuesta)
                finally:
                    await _invocar(self.event_callback, "tool_execution_finished", tool=function_call.name,
                                   duration_ms=round((time.monotonic() - started) * 1000))
            if respuestas_modelo:
                await _invocar(self.event_callback, "tool_send_started", count=len(respuestas_modelo))
                nombres = ", ".join(
                    str(respuesta.name or "desconocida")
                    for respuesta in respuestas_modelo
                )
                logger.info(
                    "[LIVE] Enviando tool_response a Gemini: herramientas=%s, cantidad=%d.",
                    nombres,
                    len(respuestas_modelo),
                )
                await session.send_tool_response(
                    function_responses=(
                        respuestas_modelo[0]
                        if len(respuestas_modelo) == 1
                        else respuestas_modelo
                    )
                )
                await _invocar(self.event_callback, "tool_send_finished", count=len(respuestas_modelo))
                logger.info(
                    "[LIVE] tool_response enviado a Gemini: herramientas=%s, cantidad=%d.",
                    nombres,
                    len(respuestas_modelo),
                )
                if retener_respuesta_posterior and not self._descartar_audio_hasta_fin_turno:
                    self._retener_audio_hasta_herramienta = True

    async def recibir(
        self,
        session,
        on_audio=None,
        on_interrupted=None,
        on_input_activity=None,
        on_input_transcription=None,
        on_output_transcription=None,
        on_turn_complete=None,
        on_tool_response=None,
        on_usage_metadata=None,
        on_input_unrecognized=None,
    ):
        """Consume todos los turnos hasta que el SDK cierre la conexión."""
        while True:
            recibio_mensaje = False
            async for mensaje in session.receive():
                recibio_mensaje = True
                await self.procesar_mensaje(
                    session,
                    mensaje,
                    on_audio=on_audio,
                    on_interrupted=on_interrupted,
                    on_input_activity=on_input_activity,
                    on_input_transcription=on_input_transcription,
                    on_output_transcription=on_output_transcription,
                    on_turn_complete=on_turn_complete,
                    on_tool_response=on_tool_response,
                    on_usage_metadata=on_usage_metadata,
                    on_input_unrecognized=on_input_unrecognized,
                )
            if not recibio_mensaje:
                return
