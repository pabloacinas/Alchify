"""Adaptador asíncrono sobre una sesión del SDK de Gemini Live."""

import inspect

from .audio import crear_blob_pcm


async def _invocar(callback, *args):
    if callback is None:
        return None
    resultado = callback(*args)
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
    ):
        self.cliente = cliente
        self.model = model
        self.config = config
        self.orchestrator = orchestrator
        self.session_handle = None
        self.require_tool_before_audio = require_tool_before_audio
        self._audio_authorized = not require_tool_before_audio
        self._retener_audio_hasta_herramienta = False
        self._audio_retenido = []
        self._descartar_audio_hasta_fin_turno = False
        self._respuesta_correctiva_pendiente = None

    @staticmethod
    def _correccion_herramienta_fallida(nombre, respuesta):
        if not isinstance(respuesta, dict):
            return None
        estado = respuesta.get("estado")
        faltantes = list(respuesta.get("datos_faltantes") or [])
        etiquetas = {
            "fecha": "la fecha", "hora": "la hora", "personas": "el número de personas",
            "ubicacion": "la zona", "nombre": "el nombre", "telefono": "el teléfono",
        }

        if nombre == "comprobar_disponibilidad" and faltantes:
            dato = etiquetas.get(faltantes[0], faltantes[0])
            return (
                "La disponibilidad NO se ha comprobado: faltan datos reales del cliente. "
                "No digas que no hay sitio. Di exactamente: "
                f"'Antes de comprobar la disponibilidad necesito {dato}. ¿Puedes indicármelo?'"
            )

        if nombre == "preparar_reserva" and estado != "propuesta_preparada":
            if faltantes:
                campo = faltantes[0]
                preguntas = {
                    "fecha": "¿Para qué fecha quieres reservar?",
                    "hora": "¿A qué hora quieres reservar?",
                    "personas": "¿Para cuántas personas sería?",
                    "ubicacion": "¿En qué zona quieres reservar?",
                    "nombre": "¿A nombre de quién hago la reserva?",
                    "telefono": "¿Qué teléfono de contacto utilizamos?",
                }
                pregunta = preguntas.get(campo, f"¿Puedes indicarme {etiquetas.get(campo, campo)}?")
                return (
                    "No se ha creado ninguna propuesta y la reserva NO está confirmada. "
                    f"Di exactamente: '{pregunta}'"
                )
            if respuesta.get("disponible") is False or estado == "sin_disponibilidad":
                return (
                    "No se ha creado ninguna propuesta. Di exactamente: "
                    "'No hay disponibilidad para esos datos. ¿Quieres probar otra hora o zona?'"
                )
            return (
                "No se ha creado ninguna propuesta y la reserva NO está confirmada. "
                "Di exactamente: 'No he podido preparar la reserva. Voy a revisar los datos contigo.'"
            )

        if nombre not in {
            "confirmar_reserva", "confirmar_modificacion", "confirmar_cancelacion",
        } or respuesta.get("exito") is True:
            return None
        if estado == "confirmacion_ambigua":
            return (
                "El intento de confirmación fue rechazado porque la respuesta era ambigua. "
                "La reserva NO está confirmada. Di exactamente: "
                "'Perdona, necesito un sí o un no claro. ¿Confirmas la reserva?'"
            )
        if estado in {"propuesta_no_encontrada", "propuesta_no_presentada"}:
            return (
                "No existe una propuesta válida y la reserva NO está confirmada. "
                "Di exactamente: 'La reserva todavía no está confirmada. Necesito "
                "volver a preparar los datos antes de pedírtelo de nuevo.'"
            )
        return (
            f"La confirmación falló con estado {estado or 'desconocido'} y la reserva NO está confirmada. "
            "Di exactamente: 'No he podido confirmar la reserva. Voy a revisar los datos contigo.'"
        )

    def retener_siguiente_respuesta_para_herramienta(self):
        """Evita una locución previa cuando un turno de reserva invoca tools.

        Sólo se activa para reservas desde el controlador telefónico. Para un
        turno normal sin tool, el audio retenido se libera al terminar el
        turno, conservando la baja latencia habitual fuera de reservas.
        """
        self._retener_audio_hasta_herramienta = True
        self._audio_retenido.clear()

    def conectar(self, session_handle=None):
        """Abre una sesión nueva o reanuda la última sesión conocida."""
        if self.config.session_resumption is not None:
            self.config.session_resumption.handle = session_handle
        return self.cliente.aio.live.connect(model=self.model, config=self.config)

    async def enviar_audio(self, session, fuente_audio, sample_rate):
        """Envía un iterador asíncrono de PCM16 a la sesión abierta."""
        async for pcm_bytes in fuente_audio:
            if pcm_bytes:
                await session.send_realtime_input(
                    audio=crear_blob_pcm(pcm_bytes, sample_rate),
                )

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
    ):
        """Procesa un mensaje del servidor respetando interrupciones y tool calls."""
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
                await _invocar(on_input_activity, "end")

        senal_vad = mensaje.voice_activity_detection_signal
        if senal_vad is not None:
            tipo_senal = getattr(senal_vad.vad_signal_type, "value", senal_vad.vad_signal_type)
            if tipo_senal == "VAD_SIGNAL_TYPE_SOS":
                self._audio_authorized = not self.require_tool_before_audio
                await _invocar(on_input_activity, "start")
            elif tipo_senal == "VAD_SIGNAL_TYPE_EOS":
                await _invocar(on_input_activity, "end")

        contenido = mensaje.server_content
        if contenido is not None:
            if contenido.interrupted:
                self._audio_authorized = not self.require_tool_before_audio
                await _invocar(on_interrupted)

            if contenido.input_transcription is not None:
                transcripcion = contenido.input_transcription
                if transcripcion.text:
                    self._audio_authorized = not self.require_tool_before_audio
                await _invocar(
                    on_input_transcription,
                    transcripcion.text or "",
                    bool(transcripcion.finished),
                )

            if contenido.output_transcription is not None:
                transcripcion = contenido.output_transcription
                if not self._descartar_audio_hasta_fin_turno:
                    await _invocar(
                        on_output_transcription,
                        transcripcion.text or "",
                        bool(transcripcion.finished),
                    )

            if contenido.model_turn is not None:
                for parte in contenido.model_turn.parts or []:
                    inline_data = parte.inline_data
                    if (
                        inline_data is not None
                        and inline_data.data
                        and self._audio_authorized
                        and not self._descartar_audio_hasta_fin_turno
                    ):
                        if self._retener_audio_hasta_herramienta:
                            self._audio_retenido.append(inline_data.data)
                        else:
                            await _invocar(on_audio, inline_data.data)

            if contenido.turn_complete:
                if self._descartar_audio_hasta_fin_turno:
                    # Una herramienta crítica rechazó la operación. Nada de
                    # ese turno llega al cliente; iniciamos otro con una
                    # respuesta segura basada en el estado real.
                    correccion = self._respuesta_correctiva_pendiente
                    self._audio_retenido.clear()
                    self._retener_audio_hasta_herramienta = False
                    self._descartar_audio_hasta_fin_turno = False
                    self._respuesta_correctiva_pendiente = None
                    if correccion:
                        await session.send_realtime_input(text=correccion)
                    return
                if self._retener_audio_hasta_herramienta:
                    for audio in self._audio_retenido:
                        await _invocar(on_audio, audio)
                    self._audio_retenido.clear()
                    self._retener_audio_hasta_herramienta = False
                await _invocar(on_turn_complete)

        if mensaje.tool_call is not None:
            if self.orchestrator is None:
                raise RuntimeError("La sesión recibió una tool call sin orquestador")
            for function_call in mensaje.tool_call.function_calls or []:
                # El modelo ya pudo haber generado audio antes de pedir la
                # herramienta. En un turno protegido nunca debe llegar al
                # cliente ni competir con la respuesta posterior al resultado.
                self._audio_retenido.clear()
                self._retener_audio_hasta_herramienta = False
                respuesta = await self.orchestrator.procesar_function_call(function_call)
                await session.send_tool_response(function_responses=respuesta)
                correccion = self._correccion_herramienta_fallida(
                    function_call.name,
                    respuesta.response,
                )
                if correccion:
                    self._descartar_audio_hasta_fin_turno = True
                    self._respuesta_correctiva_pendiente = correccion
                self._audio_authorized = True
                await _invocar(on_tool_response, function_call, respuesta)

        actualizacion = mensaje.session_resumption_update
        if actualizacion is not None and actualizacion.new_handle:
            self.session_handle = actualizacion.new_handle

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
                )
            if not recibio_mensaje:
                return
