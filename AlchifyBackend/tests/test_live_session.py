import unittest
from unittest.mock import AsyncMock, MagicMock

from google.genai import types

from alchify.voice.live.session import GeminiLiveSession


class TestGeminiLiveSession(unittest.IsolatedAsyncioTestCase):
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
            args={"mensaje": "quiero reservar"},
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
            args={"mensaje": "quiero reservar"},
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
            id="call-protected", name="comprobar_disponibilidad", response={"estado": "disponible"}
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(parts=[types.Part(
            inline_data=types.Blob(data=b"audio", mime_type="audio/pcm;rate=24000")
        )])

        adaptador.retener_siguiente_respuesta_para_herramienta()
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])

        llamada = types.FunctionCall(id="call-protected", name="comprobar_disponibilidad", args={})
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[llamada])),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )
        self.assertEqual(audio_recibido, [b"audio"])

    async def test_descarta_confirmacion_falsa_si_herramienta_falla(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="confirmar-fallida",
            name="confirmar_reserva",
            response={"exito": False, "estado": "confirmacion_ambigua"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        turnos_completos = []
        contenido_audio = types.Content(parts=[types.Part(
            inline_data=types.Blob(data=b"confirmada-falsamente", mime_type="audio/pcm;rate=24000")
        )])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
                types.FunctionCall(id="confirmar-fallida", name="confirmar_reserva", args={})
            ])),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True)),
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
            name="confirmar_reserva",
            response={"exito": True, "estado": "confirmada"},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(parts=[types.Part(
            inline_data=types.Blob(data=b"confirmada-real", mime_type="audio/pcm;rate=24000")
        )])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
                types.FunctionCall(id="confirmar-correcta", name="confirmar_reserva", args={})
            ])),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )

        self.assertEqual(audio_recibido, [b"confirmada-real"])

    async def test_no_convierte_datos_incompletos_en_falsa_falta_de_disponibilidad(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="disponibilidad-incompleta",
            name="comprobar_disponibilidad",
            response={"estado": "datos_incompletos", "datos_faltantes": ["ubicacion"]},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(parts=[types.Part(
            inline_data=types.Blob(data=b"no-hay-sitio-falso", mime_type="audio/pcm;rate=24000")
        )])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
                types.FunctionCall(id="disponibilidad-incompleta", name="comprobar_disponibilidad", args={})
            ])),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True)),
        )

        self.assertEqual(audio_recibido, [])
        texto_correctivo = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("NO se ha comprobado", texto_correctivo)
        self.assertIn("la zona", texto_correctivo)

    async def test_no_presenta_resumen_si_preparar_reserva_falla(self):
        orchestrator = AsyncMock()
        orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id="propuesta-incompleta",
            name="preparar_reserva",
            response={"estado": "datos_incompletos", "datos_faltantes": ["nombre"]},
        )
        session = AsyncMock()
        adaptador = GeminiLiveSession(None, "model", None, orchestrator=orchestrator)
        audio_recibido = []
        contenido_audio = types.Content(parts=[types.Part(
            inline_data=types.Blob(data=b"resumen-falso", mime_type="audio/pcm;rate=24000")
        )])

        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
                types.FunctionCall(id="propuesta-incompleta", name="preparar_reserva", args={})
            ])),
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=contenido_audio)),
            on_audio=audio_recibido.append,
        )
        await adaptador.procesar_mensaje(
            session,
            types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True)),
        )

        self.assertEqual(audio_recibido, [])
        texto_correctivo = session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("¿A nombre de quién", texto_correctivo)


if __name__ == "__main__":
    unittest.main()
