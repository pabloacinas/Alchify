import unittest
from unittest.mock import AsyncMock, MagicMock

from google.genai import types

from alchify_clinics.voice.live.session import (
    AUDIO_STREAM_END,
    AUDIO_STREAM_START,
    GeminiLiveSession,
)


class TestGeminiLiveSession(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def mensaje_audio(data, *, texto=None, completo=False):
        return types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=data, mime_type="audio/pcm;rate=24000"
                            ),
                        )
                    ]
                ),
                output_transcription=types.Transcription(text=texto) if texto else None,
                turn_complete=completo,
            )
        )

    async def cerrar_entrada(self, adaptador, session):
        adaptador.esperar_respuesta_cliente()

        async def fuente():
            yield AUDIO_STREAM_START
            yield AUDIO_STREAM_END

        await adaptador.enviar_audio(session, fuente(), 16000)

    async def test_turno_sin_texto_no_ejecuta_herramientas_ni_emite_despedida(self):
        orchestrator = AsyncMock()
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audios, textos = [], []
        recuperar = MagicMock()
        await self.cerrar_entrada(adaptador, session)
        llamadas = [
            types.FunctionCall(id="abandono", name="abandonar_gestion_cita", args={}),
            types.FunctionCall(id="confirmar", name="confirmar_cita", args={}),
        ]
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=llamadas),
            ),
        )
        session.send_tool_response.assert_not_awaited()
        orchestrator.procesar_function_call.assert_not_awaited()
        await adaptador.procesar_mensaje(
            session,
            self.mensaje_audio(b"despedida", texto="Hasta pronto", completo=True),
            on_audio=audios.append,
            on_output_transcription=lambda texto, final: textos.append(texto),
            on_input_unrecognized=recuperar,
        )
        self.assertEqual(audios, [])
        self.assertEqual(textos, [])
        recuperar.assert_called_once()
        await adaptador.descartar_respuesta_sin_transcripcion(session)
        respuestas = session.send_tool_response.await_args.kwargs["function_responses"]
        self.assertEqual([r.id for r in respuestas], ["abandono", "confirmar"])
        self.assertTrue(
            all(r.response["estado"] == "sin_transcripcion_cliente" for r in respuestas)
        )
        orchestrator.procesar_function_call.assert_not_awaited()
        session.send_realtime_input.assert_awaited()  # Solo los límites de actividad.
        self.assertTrue(
            all(
                "text" not in c.kwargs
                for c in session.send_realtime_input.await_args_list
            )
        )

    async def test_tool_y_cierre_retenidos_se_procesan_una_vez_tras_final_valido(self):
        orchestrator = AsyncMock()
        llamada = types.FunctionCall(
            id="disponibilidad", name="comprobar_disponibilidad", args={}
        )
        respuesta = types.FunctionResponse(
            id=llamada.id, name=llamada.name, response={"disponible": True}
        )
        orchestrator.procesar_function_call.return_value = respuesta
        session = AsyncMock()
        adaptador = GeminiLiveSession(
            None,
            "model",
            None,
            orchestrator=orchestrator,
            require_tool_before_audio=True,
        )
        audios, completo, tool_result = [], MagicMock(), AsyncMock()
        callbacks = dict(
            on_audio=audios.append,
            on_turn_complete=completo,
            on_tool_response=tool_result,
        )
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[llamada]),
            ),
            **callbacks,
        )
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"respuesta", completo=True), **callbacks
        )
        orchestrator.procesar_function_call.assert_not_awaited()
        session.send_tool_response.assert_not_awaited()
        self.assertEqual(audios, [])

        def registrar(texto, final):
            if final:
                adaptador.retener_siguiente_respuesta_para_herramienta()

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="seis, Planta Baja, a las 20:30", finished=True
                    ),
                )
            ),
            on_input_transcription=registrar,
            **callbacks,
        )
        orchestrator.procesar_function_call.assert_awaited_once_with(llamada)
        tool_result.assert_awaited_once_with(llamada, respuesta)
        session.send_tool_response.assert_awaited_once()
        self.assertEqual(audios, [b"respuesta"])
        completo.assert_called_once()

    async def test_parcial_tras_cierre_retenido_se_finaliza_sin_esperar_otro_cierre(
        self,
    ):
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)
        audios, entrada, completo = [], [], MagicMock()
        callbacks = dict(
            on_audio=audios.append,
            on_turn_complete=completo,
            on_input_transcription=lambda texto, final: entrada.append((texto, final)),
        )
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"respuesta", completo=True), **callbacks
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="para seis", finished=False
                    ),
                )
            ),
            **callbacks,
        )
        self.assertEqual(entrada, [("para seis", False), ("para seis", True)])
        self.assertEqual(audios, [b"respuesta"])
        completo.assert_called_once()

    async def test_audio_adelantado_se_conserva_si_llega_transcripcion_valida(self):
        for texto_final in ("terraza", "para dos", "sí", "no, gracias"):
            with self.subTest(texto=texto_final):
                session = AsyncMock()
                adaptador = GeminiLiveSession(None, "model", None)
                audios, salidas = [], []
                recuperar, completo = MagicMock(), MagicMock()
                callbacks = dict(
                    on_audio=audios.append,
                    on_output_transcription=lambda texto, final: salidas.append(texto),
                    on_input_unrecognized=recuperar,
                    on_turn_complete=completo,
                )
                await self.cerrar_entrada(adaptador, session)
                await adaptador.procesar_mensaje(
                    session,
                    self.mensaje_audio(b"primero", texto="De acuerdo."),
                    **callbacks,
                )
                self.assertEqual(audios, [])
                await adaptador.procesar_mensaje(
                    session,
                    types.LiveServerMessage(
                        server_content=types.LiveServerContent(
                            input_transcription=types.Transcription(
                                text=texto_final, finished=True
                            ),
                        )
                    ),
                    **callbacks,
                )
                await adaptador.procesar_mensaje(
                    session, self.mensaje_audio(b"segundo", completo=True), **callbacks
                )
                self.assertEqual(audios, [b"primero", b"segundo"])
                self.assertEqual(salidas, ["De acuerdo.", ""])
                completo.assert_called_once()
                recuperar.assert_not_called()

    async def test_transcripcion_parcial_reabre_respuesta_antes_de_herramienta(self):
        orchestrator = AsyncMock()
        llamada = types.FunctionCall(
            id="zona", name="comprobar_disponibilidad", args={}
        )
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="zona",
            name=llamada.name,
            response={"disponible": True},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        entrada, audios = [], []
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="terraza", finished=None
                    ),
                )
            ),
            on_input_transcription=lambda texto, final: entrada.append((texto, final)),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[llamada]),
            ),
            on_input_transcription=lambda texto, final: entrada.append((texto, final)),
        )
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"normal"), on_audio=audios.append
        )
        self.assertEqual(entrada, [("terraza", False), ("terraza", True)])
        orchestrator.procesar_function_call.assert_awaited_once_with(llamada)
        self.assertEqual(audios, [b"normal"])

    async def test_abandono_con_nueva_respuesta_cliente_sigue_permitido(self):
        orchestrator = AsyncMock()
        llamada = types.FunctionCall(
            id="abandono-valido", name="abandonar_gestion_cita", args={}
        )
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id=llamada.id,
            name=llamada.name,
            response={"exito": True, "estado": "gestion_abandonada"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audios = []
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="No, déjalo para otro día", finished=True
                    ),
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[llamada]),
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            self.mensaje_audio(b"despedida valida", completo=True),
            on_audio=audios.append,
        )
        orchestrator.procesar_function_call.assert_awaited_once_with(llamada)
        self.assertEqual(audios, [b"despedida valida"])

    async def test_audio_adelantado_no_elude_retencion_para_citas(self):
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)
        audios = []
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            self.mensaje_audio(b"confirmacion prematura"),
            on_audio=audios.append,
        )

        def registrar(texto, final):
            if final:
                adaptador.retener_siguiente_respuesta_para_herramienta()

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(text="sí", finished=True),
                )
            ),
            on_audio=audios.append,
            on_input_transcription=registrar,
        )
        self.assertEqual(audios, [])
        adaptador.sustituir_siguiente_respuesta("Pide que confirme los datos.")
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    turn_complete=True,
                )
            ),
            on_audio=audios.append,
        )
        self.assertEqual(audios, [])

    async def test_final_vacio_conserva_parcial_y_audio_retenido(self):
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)
        audios = []
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"adelantado"), on_audio=audios.append
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="para dos", finished=False
                    ),
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(finished=True),
                    turn_complete=True,
                )
            ),
            on_input_transcription=lambda texto, final: False if not texto else None,
            on_audio=audios.append,
        )
        self.assertEqual(audios, [b"adelantado"])

    async def test_transcripcion_rechazada_no_habilita_respuesta(self):
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)
        audios = []
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="final tardío", finished=True
                    ),
                )
            ),
            on_input_transcription=lambda *_: False,
        )
        await adaptador.procesar_mensaje(
            session,
            self.mensaje_audio(b"no autorizado", completo=True),
            on_audio=audios.append,
        )
        self.assertEqual(audios, [])

    async def test_audio_duplicado_entre_turnos_no_se_cuela_en_respuesta_nueva(self):
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)
        audios = []
        adaptador.esperar_respuesta_cliente()
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"antiguo"), on_audio=audios.append
        )
        await self.cerrar_entrada(adaptador, session)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="terraza", finished=True
                    ),
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session, self.mensaje_audio(b"nuevo", completo=True), on_audio=audios.append
        )
        self.assertEqual(audios, [b"nuevo"])

    async def test_conectar_aplica_handle_de_reanudacion(self):
        cliente = MagicMock()
        config = types.LiveConnectConfig(
            session_resumption=types.SessionResumptionConfig(transparent=True),
        )
        adaptador = GeminiLiveSession(cliente, "model", config)

        adaptador.conectar(session_handle="handle-recuperado")

        self.assertEqual(config.session_resumption.handle, "handle-recuperado")
        cliente.aio.live.connect.assert_called_once_with(model="model", config=config)

    async def test_interrumpe_antes_de_entregar_audio(self):
        eventos = []
        adaptador = GeminiLiveSession(None, "model", None)
        mensaje = types.LiveServerMessage(
            server_content=types.LiveServerContent(
                interrupted=True,
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=b"audio",
                                mime_type="audio/pcm;rate=24000",
                            ),
                        ),
                    ],
                ),
            ),
        )

        await adaptador.procesar_mensaje(
            AsyncMock(),
            mensaje,
            on_interrupted=lambda: eventos.append("clear"),
            on_audio=lambda data: eventos.append(data),
        )

        self.assertEqual(eventos, ["clear", b"audio"])

    async def test_envia_pcm_con_mime_type(self):
        async def fuente_audio():
            yield b"\0" * 640

        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)

        await adaptador.enviar_audio(session, fuente_audio(), 16000)

        blob = session.send_realtime_input.await_args.kwargs["audio"]
        self.assertEqual(blob.data, b"\0" * 640)
        self.assertEqual(blob.mime_type, "audio/pcm;rate=16000")
        session.send_realtime_input.assert_awaited_once_with(audio=blob)

    async def test_envia_fin_de_actividad(self):
        async def fuente_audio():
            yield AUDIO_STREAM_END

        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)

        await adaptador.enviar_audio(session, fuente_audio(), 16000)

        llamada = session.send_realtime_input.await_args.kwargs
        self.assertIsInstance(llamada["activity_end"], types.ActivityEnd)
        self.assertNotIn("audio_stream_end", llamada)

    async def test_envia_limites_de_actividad_explicitos(self):
        async def fuente_audio():
            yield AUDIO_STREAM_START
            yield AUDIO_STREAM_END

        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None)

        await adaptador.enviar_audio(session, fuente_audio(), 16000)

        self.assertEqual(session.send_realtime_input.await_count, 2)
        self.assertIsInstance(
            session.send_realtime_input.await_args_list[0].kwargs["activity_start"],
            types.ActivityStart,
        )
        self.assertIsInstance(
            session.send_realtime_input.await_args_list[1].kwargs["activity_end"],
            types.ActivityEnd,
        )

    async def test_responde_tool_call_correlacionada(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="call-1",
            name="procesar_turno_alchi",
            response={"texto": "Indícame la fecha."},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        function_call = types.FunctionCall(
            id="call-1",
            name="procesar_turno_alchi",
            args={"mensaje": "quiero citar"},
        )
        mensaje = types.LiveServerMessage(
            tool_call=types.LiveServerToolCall(function_calls=[function_call]),
        )

        await adaptador.procesar_mensaje(session, mensaje)

        orchestrator.procesar_function_call.assert_awaited_once_with(function_call)
        respuesta = session.send_tool_response.await_args.kwargs["function_responses"]
        self.assertEqual(respuesta.id, "call-1")

    async def test_notifica_resultado_de_herramienta(self):
        orchestrator = AsyncMock()
        respuesta = types.FunctionResponse(
            id="call-log",
            name="procesar_turno_alchi",
            response={"texto": "¿Para qué fecha?", "accion": "PEDIR_FECHA"},
        )
        orchestrator.procesar_function_call.return_value = respuesta
        callback = AsyncMock()
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        function_call = types.FunctionCall(
            id="call-log",
            name="procesar_turno_alchi",
            args={"mensaje": "quiero citar"},
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[function_call]),
            ),
            on_tool_response=callback,
        )

        callback.assert_awaited_once_with(function_call, respuesta)

    async def test_actualiza_handle_de_reanudacion(self):
        adaptador = GeminiLiveSession(None, "model", None)
        mensaje = types.LiveServerMessage(
            session_resumption_update=types.LiveServerSessionResumptionUpdate(
                new_handle="handle-2",
                resumable=True,
            ),
        )

        await adaptador.procesar_mensaje(AsyncMock(), mensaje)

        self.assertEqual(adaptador.session_handle, "handle-2")

    async def test_publica_transcripciones(self):
        entrada = []
        salida = []
        adaptador = GeminiLiveSession(None, "model", None)
        mensaje = types.LiveServerMessage(
            server_content=types.LiveServerContent(
                input_transcription=types.Transcription(text="hola", finished=True),
                output_transcription=types.Transcription(text="buenas", finished=False),
            ),
        )

        await adaptador.procesar_mensaje(
            AsyncMock(),
            mensaje,
            on_input_transcription=lambda text, final: entrada.append((text, final)),
            on_output_transcription=lambda text, final: salida.append((text, final)),
        )

        self.assertEqual(entrada, [("hola", True)])
        self.assertEqual(salida, [("buenas", False)])

    async def test_no_regenera_hora_tecnica_si_no_hay_correccion_de_salida(self):
        session = AsyncMock()
        audio_recibido = []
        adaptador = GeminiLiveSession(
            None,
            "model",
            None,
        )
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"audio", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    output_transcription=types.Transcription(
                        text="A las 20:30", finished=False
                    ),
                    model_turn=contenido_audio,
                )
            ),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )
        self.assertEqual(audio_recibido, [b"audio"])
        session.send_realtime_input.assert_not_awaited()

    async def test_finaliza_transcripciones_sin_finished_en_limites_del_turno(self):
        entrada = []
        salida = []
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()

        for texto in ("Hola, ", "quiero citar"):
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(
                        input_transcription=types.Transcription(
                            text=texto,
                            finished=None,
                        ),
                    ),
                ),
                on_input_transcription=lambda text, final: entrada.append(
                    (text, final)
                ),
            )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    output_transcription=types.Transcription(
                        text="Claro.",
                        finished=None,
                    ),
                ),
            ),
            on_input_transcription=lambda text, final: entrada.append((text, final)),
            on_output_transcription=lambda text, final: salida.append((text, final)),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True),
            ),
            on_output_transcription=lambda text, final: salida.append((text, final)),
        )

        self.assertEqual(
            entrada,
            [
                ("Hola, ", False),
                ("quiero citar", False),
                ("Hola, quiero citar", True),
            ],
        )
        self.assertEqual(salida, [("Claro.", False), ("", True)])

    async def test_no_duplica_hipotesis_acumulativas_de_transcripcion(self):
        entrada = []
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()

        for texto in ("cuarenta", "cuarenta y cinco", "cuarenta y cinco personas"):
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(
                        input_transcription=types.Transcription(
                            text=texto,
                            finished=None,
                        ),
                    ),
                ),
                on_input_transcription=lambda text, final: entrada.append(
                    (text, final)
                ),
            )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    output_transcription=types.Transcription(
                        text="De acuerdo.",
                        finished=None,
                    ),
                ),
            ),
            on_input_transcription=lambda text, final: entrada.append((text, final)),
        )

        self.assertEqual(entrada[-1], ("cuarenta y cinco personas", True))

    async def test_publica_inicio_de_actividad_de_voz(self):
        actividad = []
        adaptador = GeminiLiveSession(None, "model", None)
        mensaje = types.LiveServerMessage(
            voice_activity=types.VoiceActivity(
                voice_activity_type="ACTIVITY_START",
            ),
        )

        await adaptador.procesar_mensaje(
            AsyncMock(),
            mensaje,
            on_input_activity=actividad.append,
        )

        self.assertEqual(actividad, ["start"])

    async def test_bloquea_audio_hasta_respuesta_de_herramienta(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="call-gate",
            name="procesar_turno_alchi",
            response={"texto": "Respuesta autorizada"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(
            None,
            "model",
            None,
            orchestrator=orchestrator,
            require_tool_before_audio=True,
        )
        audio_recibido = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"audio",
                        mime_type="audio/pcm;rate=24000",
                    ),
                ),
            ],
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                voice_activity=types.VoiceActivity(
                    voice_activity_type="ACTIVITY_START",
                ),
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio),
            ),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="call-gate",
                            name="procesar_turno_alchi",
                            args={"mensaje": "hola"},
                        ),
                    ],
                ),
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio),
            ),
            on_audio=audio_recibido.append,
        )

        self.assertEqual(audio_recibido, [b"audio"])

    async def test_descarta_audio_previo_a_herramienta_en_turno_protegido(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="call-protected",
            name="comprobar_disponibilidad",
            response={"estado": "disponible"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"audio", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )

        adaptador.retener_siguiente_respuesta_para_herramienta()
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])

        llamada = types.FunctionCall(
            id="call-protected", name="comprobar_disponibilidad", args={}
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[llamada])
            ),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [b"audio"])

    async def test_descarta_confirmacion_falsa_si_herramienta_falla(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="confirmar-fallida",
            name="confirmar_cita",
            response={"exito": False, "estado": "confirmacion_ambigua"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        turnos_completos = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"confirmada-falsamente", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="confirmar-fallida", name="confirmar_cita", args={}
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
            on_turn_complete=lambda: turnos_completos.append(True),
        )

        self.assertEqual(audio_recibido, [])
        self.assertEqual(turnos_completos, [])
        texto_correctivo = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("NO está confirmada", texto_correctivo)

    async def test_permite_locucion_si_confirmacion_real_tiene_exito(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="confirmar-correcta",
            name="confirmar_cita",
            response={"exito": True, "estado": "confirmada"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"confirmada-real", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="confirmar-correcta", name="confirmar_cita", args={}
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )

        self.assertEqual(audio_recibido, [b"confirmada-real"])

    async def test_no_convierte_datos_incompletos_en_falsa_falta_de_disponibilidad(
        self,
    ):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="disponibilidad-incompleta",
            name="comprobar_disponibilidad",
            response={"estado": "datos_incompletos", "datos_faltantes": ["ubicacion"]},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"no-hay-sitio-falso", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="disponibilidad-incompleta",
                            name="comprobar_disponibilidad",
                            args={},
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )

        self.assertEqual(audio_recibido, [])
        texto_correctivo = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("NO se ha comprobado", texto_correctivo)
        self.assertIn("la zona", texto_correctivo)

    async def test_no_presenta_resumen_si_preparar_cita_falla(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="propuesta-incompleta",
            name="preparar_cita",
            response={"estado": "datos_incompletos", "datos_faltantes": ["nombre"]},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(
            parts=[
                types.Part(
                    inline_data=types.Blob(
                        data=b"resumen-falso", mime_type="audio/pcm;rate=24000"
                    )
                )
            ]
        )

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="propuesta-incompleta", name="preparar_cita", args={}
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(model_turn=contenido_audio)
            ),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )

        self.assertEqual(audio_recibido, [])
        texto_correctivo = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("solo por el nombre", texto_correctivo)

    async def test_turn_complete_sin_audio_no_reabre_el_microfono(self):
        adaptador = GeminiLiveSession(None, "model", None)
        turnos = []

        await adaptador.procesar_mensaje(
            AsyncMock(),
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True),
            ),
            on_turn_complete=lambda: turnos.append("completo"),
        )

        self.assertEqual(turnos, [])

    async def test_solo_una_respuesta_audible_por_turno_del_cliente(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        audios = []
        turnos = []
        contenido = lambda data: types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=data, mime_type="audio/pcm;rate=24000"
                            )
                        )
                    ]
                )
            )
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(
                        text="miércoles 23", finished=True
                    )
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session, contenido(b"respuesta-1"), on_audio=audios.append
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
            on_turn_complete=lambda: turnos.append(True),
        )
        await adaptador.procesar_mensaje(
            session, contenido(b"respuesta-duplicada"), on_audio=audios.append
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
            on_turn_complete=lambda: turnos.append(True),
        )

        self.assertEqual(audios, [b"respuesta-1"])
        self.assertEqual(turnos, [True])

    async def test_nuevo_turno_final_habilita_otra_respuesta(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        audios = []

        async def turno(texto, audio):
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(
                        input_transcription=types.Transcription(
                            text=texto, finished=True
                        )
                    )
                ),
            )
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(
                        model_turn=types.Content(
                            parts=[
                                types.Part(
                                    inline_data=types.Blob(
                                        data=audio, mime_type="audio/pcm;rate=24000"
                                    )
                                )
                            ]
                        )
                    )
                ),
                on_audio=audios.append,
            )
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(turn_complete=True)
                ),
            )

        await turno("primer turno", b"uno")
        await turno("segundo turno", b"dos")

        self.assertEqual(audios, [b"uno", b"dos"])

    async def test_transcripcion_de_respuesta_duplicada_tambien_se_descarta(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        salidas = []
        audio = types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=b"audio", mime_type="audio/pcm;rate=24000"
                            )
                        )
                    ]
                )
            )
        )

        await adaptador.procesar_mensaje(session, audio, on_audio=lambda _: None)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    output_transcription=types.Transcription(
                        text="repetida", finished=True
                    )
                )
            ),
            on_output_transcription=lambda text, final: salidas.append((text, final)),
        )

        self.assertEqual(salidas, [])

    async def test_varios_turnos_internos_de_herramienta_no_notifican_fin(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.side_effect = [
            types.FunctionResponse(
                id="uno", name="comprobar_disponibilidad", response={"disponible": True}
            ),
            types.FunctionResponse(
                id="dos", name="comprobar_disponibilidad", response={"disponible": True}
            ),
        ]
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        session = AsyncMock()
        turnos = []

        for call_id in ("uno", "dos"):
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    tool_call=types.LiveServerToolCall(
                        function_calls=[
                            types.FunctionCall(
                                id=call_id, name="comprobar_disponibilidad", args={}
                            )
                        ]
                    )
                ),
            )
            await adaptador.procesar_mensaje(
                session,
                types.LiveServerMessage(
                    server_content=types.LiveServerContent(turn_complete=True)
                ),
                on_turn_complete=lambda: turnos.append(call_id),
            )

        self.assertEqual(turnos, [])
        self.assertEqual(session.send_tool_response.await_count, 2)

    async def test_function_calls_del_mismo_mensaje_se_responden_en_un_lote(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.side_effect = [
            types.FunctionResponse(
                id="a", name="comprobar_disponibilidad", response={"disponible": True}
            ),
            types.FunctionResponse(
                id="b", name="comprobar_disponibilidad", response={"disponible": True}
            ),
            types.FunctionResponse(
                id="c", name="comprobar_disponibilidad", response={"disponible": True}
            ),
        ]
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        session = AsyncMock()
        llamadas = [
            types.FunctionCall(id=call_id, name="comprobar_disponibilidad", args={})
            for call_id in ("a", "b", "c")
        ]

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=llamadas)
            ),
        )

        session.send_tool_response.assert_awaited_once()
        respuestas = session.send_tool_response.await_args.kwargs["function_responses"]
        self.assertEqual([respuesta.id for respuesta in respuestas], ["a", "b", "c"])

    async def test_confirmacion_rechazada_genera_correccion_segura(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="rechazada",
            name="confirmar_cita",
            response={"exito": False, "estado": "confirmacion_rechazada"},
        )
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        session = AsyncMock()

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="rechazada", name="confirmar_cita", args={}
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )

        correccion = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("NO está confirmada", correccion)
        self.assertIn("qué dato desea cambiar", correccion)

    async def test_hora_no_autorizada_descarta_la_respuesta_temporal(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="hora-injustificada",
            name="consultar_hora_actual",
            response={"exito": False, "estado": "herramienta_no_autorizada"},
        )
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        session = AsyncMock()

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="hora-injustificada",
                            name="consultar_hora_actual",
                            args={},
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )

        correccion = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("No menciones la hora", correccion)
        self.assertIn("última petición", correccion)

    async def test_hora_ambigua_pide_elegir_sin_fingir_falta_de_disponibilidad(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="hora-ambigua",
            name="comprobar_disponibilidad",
            response={"estado": "datos_ambiguos", "datos_faltantes": ["hora"]},
        )
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        session = AsyncMock()

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="hora-ambigua", name="comprobar_disponibilidad", args={}
                        )
                    ]
                )
            ),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )

        correccion = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("más de una opción", correccion)
        self.assertIn("elija una sola", correccion)
        self.assertIn("NO se ha comprobado", correccion)

    async def test_fecha_cerrada_conserva_el_motivo_del_calendario(self):
        correccion = GeminiLiveSession._correccion_herramienta_fallida(
            "comprobar_disponibilidad",
            {
                "estado": "fecha_invalida",
                "razon": "El local está cerrado ese día.",
            },
        )

        self.assertIn("El local está cerrado ese día", correccion)
        self.assertIn("No lo atribuyas a la hora", correccion)

    async def test_audio_retenido_cuenta_como_unica_respuesta(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        audios = []
        adaptador.retener_siguiente_respuesta_para_herramienta()
        mensaje_audio = types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=b"retenido", mime_type="audio/pcm;rate=24000"
                            )
                        )
                    ]
                )
            )
        )

        await adaptador.procesar_mensaje(session, mensaje_audio, on_audio=audios.append)
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
            on_audio=audios.append,
        )
        await adaptador.procesar_mensaje(session, mensaje_audio, on_audio=audios.append)

        self.assertEqual(audios, [b"retenido"])

    async def test_respuesta_interna_se_oye_aunque_no_haya_nuevo_audio_cliente(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        audios = []
        mensaje_audio = lambda data: types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=data, mime_type="audio/pcm;rate=24000"
                            )
                        )
                    ]
                )
            )
        )

        await adaptador.procesar_mensaje(
            session, mensaje_audio(b"normal"), on_audio=audios.append
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )
        adaptador.iniciar_respuesta_interna()
        await adaptador.procesar_mensaje(
            session, mensaje_audio(b"timeout"), on_audio=audios.append
        )

        self.assertEqual(audios, [b"normal", b"timeout"])

    async def test_sustituye_una_respuesta_no_fiable_antes_de_emitir_audio(self):
        adaptador = GeminiLiveSession(None, "model", None)
        session = AsyncMock()
        audios = []
        mensaje_audio = lambda data: types.LiveServerMessage(
            server_content=types.LiveServerContent(
                model_turn=types.Content(
                    parts=[
                        types.Part(
                            inline_data=types.Blob(
                                data=data, mime_type="audio/pcm;rate=24000"
                            )
                        )
                    ]
                )
            )
        )
        adaptador.sustituir_siguiente_respuesta(
            "Di que el equipo del clinice debe confirmarlo."
        )

        await adaptador.procesar_mensaje(
            session, mensaje_audio(b"afirmacion-inventada"), on_audio=audios.append
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True)
            ),
        )
        await adaptador.procesar_mensaje(
            session, mensaje_audio(b"respuesta-segura"), on_audio=audios.append
        )

        self.assertEqual(audios, [b"respuesta-segura"])
        instruccion = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("equipo del clinice", instruccion)

    async def test_codigo_de_confirmacion_no_se_expone_al_modelo(self):
        orchestrator = AsyncMock()
        respuesta_completa = types.FunctionResponse(
            id="confirmada",
            name="confirmar_cita",
            response={
                "exito": True,
                "estado": "confirmada",
                "codigo": "533082",
                "cita_id": 156,
                "canal": "WhatsApp",
            },
        )
        orchestrator.procesar_function_call.return_value = respuesta_completa
        callback = AsyncMock()
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        llamada = types.FunctionCall(id="confirmada", name="confirmar_cita", args={})

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[llamada])
            ),
            on_tool_response=callback,
        )

        visible = session.send_tool_response.await_args.kwargs["function_responses"]
        self.assertNotIn("codigo", visible.response)
        self.assertEqual(visible.response["cita_id"], 156)
        callback.assert_awaited_once_with(llamada, respuesta_completa)

    async def test_solicitud_admisible_conserva_confirmacion_pendiente_para_el_modelo(
        self,
    ):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="pendiente",
            name="comprobar_disponibilidad",
            response={
                "estado": "solicitud_admisible",
                "disponible": True,
                "requiere_confirmacion_clinica": True,
            },
        )
        session = AsyncMock()
        adapter = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        await adapter.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="pendiente", name="comprobar_disponibilidad", args={}
                        ),
                    ]
                ),
            ),
        )
        visible = session.send_tool_response.await_args.kwargs[
            "function_responses"
        ].response
        self.assertEqual(visible["estado"], "solicitud_admisible")
        self.assertTrue(visible["requiere_confirmacion_clinica"])
        self.assertNotIn("disponible", visible)
        self.assertNotIn("siguiente_paso", visible)

    async def test_nuevo_codigo_de_modificacion_tampoco_se_expone(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="modificada",
            name="confirmar_modificacion",
            response={"exito": True, "estado": "modificada", "nuevo_codigo": "654321"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(
                    function_calls=[
                        types.FunctionCall(
                            id="modificada", name="confirmar_modificacion", args={}
                        )
                    ]
                )
            ),
        )

        visible = session.send_tool_response.await_args.kwargs["function_responses"]
        self.assertNotIn("nuevo_codigo", visible.response)
        self.assertEqual(visible.response["estado"], "modificada")

    async def test_codigo_se_conserva_internamente_si_la_herramienta_falla(self):
        llamada = types.FunctionCall(id="fallida", name="confirmar_cita", args={})
        respuesta = types.FunctionResponse(
            id="fallida",
            name="confirmar_cita",
            response={"exito": False, "estado": "error", "codigo": "diagnostico"},
        )

        visible = GeminiLiveSession._respuesta_visible_para_modelo(llamada, respuesta)

        self.assertIs(visible, respuesta)


if __name__ == "__main__":
    unittest.main()


def test_falta_de_comensales_no_vuelve_a_pedir_la_hora_conocida():
    correction = GeminiLiveSession._correccion_herramienta_fallida(
        "comprobar_disponibilidad",
        {
            "estado": "datos_incompletos",
            "datos_faltantes": ["personas"],
            "hora_para_voz": "las tres de la tarde",
        },
    )
    assert "solo por el número de personas" in correction
    assert "Conserva los demás datos conocidos" in correction
    assert "Di exactamente" not in correction
