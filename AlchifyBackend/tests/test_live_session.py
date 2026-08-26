import unittest
from unittest.mock import AsyncMock

from google.genai import types

from alchify.voice.live.session import GeminiLiveSession


class TestGeminiLiveSession(unittest.IsolatedAsyncioTestCase):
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


if __name__ == "__main__":
    unittest.main()
