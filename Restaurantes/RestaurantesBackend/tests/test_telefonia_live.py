import asyncio
import base64
import json
import logging
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from google.genai import types

from alchify.config import Config
from alchify.telephony.audio import LiveToTwilioAudio, TwilioToLiveAudio, es_silencio_mulaw
from alchify.telephony.live import (
    ControladorTelefoniaLive,
    _FIN,
    _detalle_cierre_live,
    _es_cierre_live_recuperable,
    gestionar_media_live,
)
from alchify.telephony import logger as telefonia_logger
from alchify.voice.live.session import AUDIO_STREAM_END, AUDIO_STREAM_START, GeminiLiveSession
from alchify.voice.live.response_wait import ResponseWaitBudget


class TestTelefoniaLiveAudio(unittest.TestCase):

    def test_convierte_frame_twilio_a_pcm_live(self):
        codec = TwilioToLiveAudio()

        primer_chunk = codec.convertir(b"\xff" * 160)
        segundo_chunk = codec.convertir(b"\xff" * 160)

        self.assertIn(len(primer_chunk), (638, 640))
        self.assertEqual(len(segundo_chunk), 640)
        self.assertEqual(len(primer_chunk) % 2, 0)

    def test_convierte_pcm_live_a_frames_twilio(self):
        codec = LiveToTwilioAudio()
        pcm_segundo = b"\0\0" * 24000

        frames = codec.convertir(pcm_segundo)

        self.assertEqual(len(frames), 50)
        self.assertTrue(all(len(frame) == 160 for frame in frames))

    def test_conserva_audio_parcial_entre_chunks(self):
        codec = LiveToTwilioAudio()

        primeros = codec.convertir(b"\0\0" * 240)
        segundos = codec.convertir(b"\0\0" * 240)

        self.assertEqual(primeros, [])
        self.assertEqual(len(segundos), 1)
        self.assertEqual(len(segundos[0]), 160)

    def test_reset_descarta_audio_pendiente_de_barge_in(self):
        codec = LiveToTwilioAudio()
        codec.convertir(b"\0\0" * 240)

        codec.reset()
        frames = codec.convertir(b"\0\0" * 240)

        self.assertEqual(frames, [])

    def test_rechaza_pcm_incompleto(self):
        with self.assertRaises(ValueError):
            LiveToTwilioAudio().convertir(b"\0")

    def test_detecta_silencio_mulaw(self):
        self.assertTrue(es_silencio_mulaw(b"\xff" * 160))


class TestControladorTelefoniaLive(unittest.IsolatedAsyncioTestCase):
    def crear_controlador_parcial(self):
        controlador = object.__new__(ControladorTelefoniaLive)
        controlador.ws = AsyncMock()
        controlador.ws.application_state = MagicMock()
        controlador.stream_sid = "stream-1"
        controlador.telefono = "+34600000000"
        controlador._send_lock = asyncio.Lock()
        controlador._entrada = asyncio.Queue()
        controlador._salida = asyncio.Queue()
        controlador._codec_salida = MagicMock()
        controlador._codec_entrada = MagicMock()
        controlador._codec_entrada.convertir.return_value = b"pcm"
        controlador._generacion_audio = 0
        controlador._transcripcion_salida = []
        controlador._cuelgue_pendiente = False
        controlador._esperando_despedida = False
        controlador._audio_terminal_iniciado = False
        controlador._silencio_final_pendiente = []
        controlador._frames_audio_final_enviados = 0
        controlador._saludo_completado = True
        controlador._cliente_ha_hablado = False
        controlador._escuchando_usuario = False
        controlador._estado_audio = "PROCESSING"
        controlador._turno_audio_emitido = False
        controlador._contador_marcas_escucha = 0
        controlador._marca_escucha_pendiente = None
        controlador._mark_enviado = False
        controlador._mark_nombre = "alchi-fin-stream-1"
        controlador._marca_final_enviada_en = None
        controlador._cierre_confirmado = False
        controlador._finalizada_en = None
        controlador._historial_estado = "en_curso"
        controlador._response_wait = ResponseWaitBudget()
        controlador._timeout_cuelgue_task = None
        controlador._timeout_respuesta_task = None
        controlador._timeout_audio_incomprensible_task = None
        controlador._timeout_intervencion_task = None
        controlador._turno_escucha = 0
        controlador._voz_detectada_en_turno = False
        controlador._texto_detectado_en_turno = False
        controlador._frames_audio_activo_consecutivos = 0
        controlador._frames_silencio_consecutivos = 0
        controlador._esperando_transcripcion_final = False
        controlador._ignorar_transcripciones_hasta_nueva_voz = False
        controlador._live_session = None
        controlador._inicio_llamada = 0
        controlador._primer_frame_enviado = False
        controlador._tool_response_at = None
        controlador._turno_iniciado_en = None
        controlador.historial = None
        controlador.llamada_id = None
        controlador.call_sid = "CA123"
        controlador._saludo_dinamico = False
        controlador._stream_adjuntado = asyncio.Event()
        controlador._stream_adjuntado.set()
        controlador.prewarm_ready_event = asyncio.Event()
        controlador._primer_audio_gemini_event = asyncio.Event()
        controlador._prewarm_iniciado_en = 0
        controlador._stream_adjuntado_en = None
        controlador._accion_final = None
        controlador._transferida_a = None
        controlador._log_conversacion = []
        controlador.restaurant = MagicMock(assistant_name="Alchi")
        # object.__new__ omite __init__, pero los métodos ejercitados esperan
        # el adaptador Gemini Live que el constructor siempre configura.
        controlador.live = MagicMock()
        controlador.live.descartar_respuesta_sin_transcripcion = AsyncMock()
        controlador.orchestrator = MagicMock()
        controlador.orchestrator._en_curso = {}
        controlador.orchestrator._pedido_flujo.estado_publico.return_value = {}
        controlador.activo = True
        controlador.log = MagicMock()
        return controlador

    async def test_fuente_audio_propaga_fin_aunque_escucha_este_cerrada(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = False
        controlador._entrada.put_nowait(AUDIO_STREAM_END)

        fuente = controlador._fuente_audio()

        self.assertIs(await anext(fuente), AUDIO_STREAM_END)
        await fuente.aclose()

    async def test_fuente_audio_propaga_inicio_de_actividad(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = False
        controlador._entrada.put_nowait(AUDIO_STREAM_START)

        fuente = controlador._fuente_audio()

        self.assertIs(await anext(fuente), AUDIO_STREAM_START)
        await fuente.aclose()

    async def test_fuente_audio_descarta_pcm_si_escucha_esta_cerrada(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = False
        controlador._entrada.put_nowait(b"pcm")
        controlador._entrada.put_nowait(_FIN)

        with self.assertRaises(StopAsyncIteration):
            await anext(controlador._fuente_audio())

    async def test_reconecta_una_vez_tras_cierre_1011(self):
        class CierreLive(RuntimeError):
            code = 1011
            reason = "Input data processing failed"

        controlador = self.crear_controlador_parcial()
        controlador._cliente_ha_hablado = True
        controlador._enviar_audio_twilio = AsyncMock()
        controlador.live = MagicMock()
        controlador.live.session_handle = "handle-1"
        controlador.live.enviar_audio = AsyncMock()
        controlador.live.recibir = AsyncMock(
            side_effect=[CierreLive("1011 Input data processing failed"), None]
        )
        primera_sesion = AsyncMock()
        segunda_sesion = AsyncMock()
        primer_contexto = AsyncMock()
        primer_contexto.__aenter__.return_value = primera_sesion
        segundo_contexto = AsyncMock()
        segundo_contexto.__aenter__.return_value = segunda_sesion
        controlador.live.conectar.side_effect = [primer_contexto, segundo_contexto]

        with (
            patch("alchify.telephony.live.cargar_saludo_mulaw", return_value=[]),
            patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()),
        ):
            await controlador.ejecutar()

        self.assertEqual(controlador._historial_estado, "en_curso")
        self.assertEqual(controlador.live.conectar.call_count, 2)
        self.assertEqual(
            controlador.live.conectar.call_args_list[1].kwargs["session_handle"],
            "handle-1",
        )
        texto = segunda_sesion.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("problema al procesar la solicitud", texto)
        self.assertIn("Repíteme lo último para continuar", texto)
        self.assertIn("No uses herramientas durante este aviso", texto)
        self.assertIn("conserva su última transcripción", texto)
        self.assertTrue(any("reconectando (1/1" in call.args[0] for call in controlador.log.call_args_list))

    async def test_diagnostic_does_not_label_informational_tool_as_failed(self):
        for result, expected in (({"estado": "disponible"}, None), ({"exito": False}, False), ({"exito": True}, True)):
            controlador = self.crear_controlador_parcial()
            function = MagicMock()
            function.name = "consultar_disponibilidad"
            with patch("alchify.telephony.live.emit_diagnostic", return_value="{}") as emit:
                await controlador._on_tool_response(
                    function,
                    MagicMock(response=result),
                )
            self.assertIs(emit.call_args.kwargs["success"], expected)

    async def test_recovery_without_client_input_never_invents_a_previous_turn(self):
        class CierreLive(RuntimeError):
            code = 1011

        for greeting_completed in (False, True):
            with self.subTest(greeting_completed=greeting_completed):
                controlador = self.crear_controlador_parcial()
                controlador._saludo_dinamico = True
                controlador._saludo_completado = greeting_completed
                controlador._cliente_ha_hablado = False
                controlador._enviar_audio_twilio = AsyncMock()
                controlador.live.session_handle = None
                controlador.live.enviar_audio = AsyncMock()
                controlador.live.recibir = AsyncMock(side_effect=[CierreLive("Resource exhausted"), None])
                contexts = [AsyncMock(), AsyncMock()]
                sessions = [AsyncMock(), AsyncMock()]
                for context, session in zip(contexts, sessions):
                    context.__aenter__.return_value = session
                controlador.live.conectar.side_effect = contexts
                with patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()):
                    await controlador.ejecutar()
                instruction = sessions[1].send_realtime_input.await_args.kwargs["text"]
                self.assertNotIn("¿Puedes repetirme lo último", instruction)
                self.assertIn("Todavía no hay una petición" if greeting_completed else "El cliente acaba de llamar", instruction)

    async def test_flujo_wav_conecta_gemini_despues_sin_pedir_otro_saludo(self):
        controlador = self.crear_controlador_parcial()
        controlador._enviar_audio_twilio = AsyncMock()
        controlador._salida = MagicMock()
        controlador._salida.empty.side_effect = [False, True]
        controlador.live = MagicMock()
        controlador.live.enviar_audio = AsyncMock()
        controlador.live.recibir = AsyncMock(return_value=None)
        contexto = AsyncMock()
        sesion = AsyncMock()
        contexto.__aenter__.return_value = sesion
        controlador.live.conectar.return_value = contexto

        with patch("alchify.telephony.live.cargar_saludo_mulaw", return_value=[b"x" * 160]) as saludo:
            await controlador.ejecutar()

        saludo.assert_called_once()
        sesion.send_realtime_input.assert_not_awaited()

    async def test_flujo_dinamico_no_carga_wav_y_pide_saludo_a_la_misma_sesion(self):
        controlador = self.crear_controlador_parcial()
        controlador._saludo_dinamico = True
        controlador.restaurant.initial_greeting = "TEXTO PREFIJADO QUE NO DEBE LEERSE"
        controlador._enviar_audio_twilio = AsyncMock()
        controlador.live = MagicMock()
        controlador.live.enviar_audio = AsyncMock()
        controlador.live.recibir = AsyncMock(return_value=None)
        contexto = AsyncMock()
        sesion = AsyncMock()
        contexto.__aenter__.return_value = sesion
        controlador.live.conectar.return_value = contexto

        with patch("alchify.telephony.live.cargar_saludo_mulaw") as saludo:
            await controlador.ejecutar()

        saludo.assert_not_called()
        instruccion = sesion.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("Si las instrucciones específicas de la sede fijan un saludo, respétalo", instruccion)
        self.assertIn("en caso contrario, improvísalo", instruccion)
        self.assertNotIn(controlador.restaurant.initial_greeting, instruccion)

    def test_clasifica_cierre_live_recuperable_con_detalle(self):
        error = RuntimeError("1011 None. Input data processing failed.")

        self.assertTrue(_es_cierre_live_recuperable(error))
        self.assertEqual(_detalle_cierre_live(error), (1011, None))

    async def test_un_segundo_cierre_1011_termina_como_error(self):
        class CierreLive(RuntimeError):
            code = 1011

        controlador = self.crear_controlador_parcial()
        controlador._avisar_fallo_conexion = AsyncMock()
        controlador._enviar_audio_twilio = AsyncMock()
        controlador.live = MagicMock()
        controlador.live.session_handle = "handle-1"
        controlador.live.enviar_audio = AsyncMock()
        controlador.live.recibir = AsyncMock(
            side_effect=[CierreLive("primer cierre"), CierreLive("segundo cierre")]
        )
        contextos = []
        for _ in range(2):
            contexto = AsyncMock()
            contexto.__aenter__.return_value = AsyncMock()
            contextos.append(contexto)
        controlador.live.conectar.side_effect = contextos

        with (
            patch("alchify.telephony.live.cargar_saludo_mulaw", return_value=[]),
            patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()),
        ):
            await controlador.ejecutar()

        self.assertEqual(controlador.live.conectar.call_count, 2)
        self.assertEqual(controlador._historial_estado, "error")
        self.assertTrue(any("tipo=CierreLive" in call.args[0] for call in controlador.log.call_args_list))

    async def test_interrupcion_del_proveedor_no_corta_audio_ni_envia_clear(self):
        controlador = self.crear_controlador_parcial()
        controlador._salida.put_nowait((0, b"frame-antiguo"))

        await controlador._on_interrupted()

        self.assertEqual(await controlador._salida.get(), (0, b"frame-antiguo"))
        controlador._codec_salida.reset.assert_not_called()
        controlador.ws.send_text.assert_not_awaited()

    async def test_audio_live_se_encola_con_generacion_actual(self):
        controlador = self.crear_controlador_parcial()
        controlador._generacion_audio = 3
        controlador._codec_salida.convertir.return_value = [b"a" * 160, b"b" * 160]

        with patch("alchify.telephony.live.es_silencio_mulaw", return_value=False):
            await controlador._on_audio(b"pcm")

        self.assertEqual(await controlador._salida.get(), (3, b"a" * 160))
        self.assertEqual(await controlador._salida.get(), (3, b"b" * 160))

    async def test_descarta_audio_entrante_mientras_alchi_habla(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_entrada = MagicMock()
        controlador._estado_audio = "PLAYING"

        controlador.recibir_mulaw(b"audio")
        controlador.recibir_mulaw(b"audio")

        controlador._codec_entrada.convertir.assert_not_called()
        self.assertTrue(controlador._entrada.empty())
        controlador._habilitar_escucha_usuario()
        registro = controlador.log.call_args_list[0].args[0]
        self.assertIn('"evento": "audio_cliente_descartado"', registro)
        self.assertIn('"frames": 2', registro)

    async def test_mark_de_fin_de_locucion_habilita_entrada(self):
        controlador = self.crear_controlador_parcial()
        controlador._marca_escucha_pendiente = "alchi-listen-stream-1-1"

        await controlador.procesar_evento_twilio({
            "event": "mark",
            "mark": {"name": "alchi-listen-stream-1-1"},
        })

        self.assertTrue(controlador._escuchando_usuario)
        self.assertIsNone(controlador._marca_escucha_pendiente)

    async def test_silencio_de_siete_segundos_pide_repeticion(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._turno_escucha = 1
        controlador._live_session = AsyncMock()

        with patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()):
            await controlador._reintentar_si_silencio(1)

        controlador._live_session.send_realtime_input.assert_awaited_once()
        texto = controlador._live_session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("no te he entendido", texto)
        self.assertFalse(controlador._escuchando_usuario)

    async def test_inicio_de_voz_cancela_timeout_y_activa_protecciones(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._turno_escucha = 2
        controlador._live_session = AsyncMock()
        timeout_respuesta = MagicMock(done=MagicMock(return_value=False))
        controlador._timeout_respuesta_task = timeout_respuesta
        tareas = []

        def crear_tarea(corutina):
            corutina.close()
            tarea = MagicMock(done=MagicMock(return_value=False))
            tareas.append(tarea)
            return tarea

        with patch("alchify.telephony.live.asyncio.create_task", side_effect=crear_tarea):
            await controlador._on_input_activity("start")

        timeout_respuesta.cancel.assert_called_once()
        self.assertTrue(controlador._voz_detectada_en_turno)
        self.assertEqual(len(tareas), 1)
        self.assertIsNone(controlador._timeout_audio_incomprensible_task)
        self.assertIs(controlador._timeout_intervencion_task, tareas[0])

    async def test_audio_twilio_cancela_timeout_sin_esperar_al_vad(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._turno_escucha = 2
        controlador._live_session = AsyncMock()
        timeout_respuesta = MagicMock(done=MagicMock(return_value=False))
        controlador._timeout_respuesta_task = timeout_respuesta
        tareas = []

        def crear_tarea(corutina):
            corutina.close()
            tarea = MagicMock(done=MagicMock(return_value=False))
            tareas.append(tarea)
            return tarea

        with (
            patch("alchify.telephony.live.es_silencio_mulaw", return_value=False),
            patch("alchify.telephony.live.asyncio.create_task", side_effect=crear_tarea),
        ):
            controlador.recibir_mulaw(b"audio-1")
            controlador.recibir_mulaw(b"audio-2")
            timeout_respuesta.cancel.assert_not_called()
            controlador.recibir_mulaw(b"audio-3")

        timeout_respuesta.cancel.assert_called_once()
        self.assertTrue(controlador._voz_detectada_en_turno)
        self.assertEqual(len(tareas), 1)
        self.assertIsNone(controlador._timeout_audio_incomprensible_task)
        self.assertEqual(controlador._entrada.qsize(), 3)
        self.assertIn("audio de Twilio", controlador.log.call_args.args[0])

    async def test_silencio_twilio_no_cancela_timeout(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._live_session = AsyncMock()
        timeout_respuesta = MagicMock(done=MagicMock(return_value=False))
        controlador._timeout_respuesta_task = timeout_respuesta

        with patch("alchify.telephony.live.es_silencio_mulaw", return_value=True):
            for _ in range(5):
                controlador.recibir_mulaw(b"silencio")

        timeout_respuesta.cancel.assert_not_called()
        self.assertFalse(controlador._voz_detectada_en_turno)

    async def test_silencio_tras_hablar_finaliza_audio_sin_esperar_limite(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._live_session = AsyncMock()

        with (
            patch("alchify.telephony.live.es_silencio_mulaw", side_effect=[False] * 3 + [True] * 3),
            patch.object(Config, "LIVE_SILENCE_DURATION_MS", 60),
        ):
            for _ in range(6):
                controlador.recibir_mulaw(b"audio")

        self.assertFalse(controlador._escuchando_usuario)
        self.assertTrue(controlador._esperando_transcripcion_final)
        for _ in range(6):
            self.assertEqual(await controlador._entrada.get(), b"pcm")
        self.assertIs(await controlador._entrada.get(), AUDIO_STREAM_END)
        self.assertIn(
            "AUDIO_STREAM_END encolado para Gemini",
            controlador.log.call_args.args[0],
        )

    async def test_final_143_ms_despues_de_turn_complete_se_acepta_y_libera_respuesta(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_entrada.convertir.return_value = b"\0" * 640
        controlador._live_session = AsyncMock()
        controlador.orchestrator = MagicMock()
        controlador.orchestrator.debe_retener_audio_proximo_turno.return_value = False
        controlador._diagnosticar = MagicMock()
        controlador.live = GeminiLiveSession(None, "model", None)
        audios, completo = [], MagicMock()
        texto = "Para seis personas, en Planta Baja, a las ocho y media de la tarde."

        async def entrada():
            while not controlador._entrada.empty():
                yield controlador._entrada.get_nowait()

        async def primer_turno():
            yield types.LiveServerMessage(server_content=types.LiveServerContent(
                model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(
                    data=b"respuesta retenida", mime_type="audio/pcm;rate=24000",
                ))]),
                output_transcription=types.Transcription(text="¿A nombre de quién?", finished=True),
                turn_complete=True,
            ))

        async def transcripcion_retrasada():
            # El SDK puede terminar receive() al ver turn_complete. El final
            # llega en la siguiente iteración, sin que el cliente diga «hola».
            self.assertTrue(controlador._esperando_transcripcion_final)
            self.assertFalse(controlador._escuchando_usuario)
            self.assertFalse(controlador._ignorar_transcripciones_hasta_nueva_voz)
            self.assertEqual(audios, [])
            await asyncio.sleep(0.143)
            yield types.LiveServerMessage(server_content=types.LiveServerContent(
                input_transcription=types.Transcription(text=texto, finished=True),
            ))

        async def fin():
            if False:
                yield

        controlador._live_session.receive = MagicMock(side_effect=[
            primer_turno(), transcripcion_retrasada(), fin(),
        ])
        try:
            controlador._habilitar_escucha_usuario()
            with patch.object(Config, "LIVE_SILENCE_DURATION_MS", 1000):
                for frame in [b"\x00" * 160] * 3 + [b"\xff" * 160] * 50:
                    controlador.recibir_mulaw(frame)
            await controlador.live.enviar_audio(controlador._live_session, entrada(), 16000)
            await controlador.live.recibir(
                controlador._live_session,
                on_audio=audios.append,
                on_input_transcription=controlador._on_input_transcription,
                on_output_transcription=controlador._on_output_transcription,
                on_turn_complete=completo,
                on_input_unrecognized=controlador._on_input_unrecognized,
            )
            controlador.orchestrator.registrar_turno_cliente.assert_called_once_with(texto)
            self.assertEqual(audios, [b"respuesta retenida"])
            completo.assert_called_once()
            self.assertFalse(controlador._esperando_transcripcion_final)
            self.assertFalse(controlador._ignorar_transcripciones_hasta_nueva_voz)
            self.assertIsNone(controlador._timeout_audio_incomprensible_task)
            eventos = [c.args[0] for c in controlador._diagnosticar.call_args_list]
            self.assertNotIn("client_turn_without_transcript", eventos)
            self.assertNotIn("client_repeat_requested", eventos)
        finally:
            controlador.detener()

    async def test_ruido_sin_texto_pide_repeticion_sin_abandonar_la_reserva(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_entrada.convertir.return_value = b"\0" * 640
        controlador._live_session = AsyncMock()
        controlador.orchestrator = MagicMock()
        controlador.orchestrator.procesar_function_call = AsyncMock()
        controlador.live = GeminiLiveSession(None, "model", None, orchestrator=controlador.orchestrator)
        audios = []
        callbacks = dict(on_audio=audios.append,
                         on_input_transcription=controlador._on_input_transcription,
                         on_output_transcription=controlador._on_output_transcription,
                         on_turn_complete=controlador._on_turn_complete,
                         on_input_unrecognized=controlador._on_input_unrecognized)
        try:
            controlador._habilitar_escucha_usuario()
            with patch.object(Config, "LIVE_SILENCE_DURATION_MS", 1000):
                for _ in range(3):
                    controlador.recibir_mulaw(b"\x00" * 160)
                for _ in range(50):
                    controlador.recibir_mulaw(b"\xff" * 160)
            self.assertTrue(controlador._esperando_transcripcion_final)
            self.assertFalse(controlador._texto_detectado_en_turno)

            async def entrada():
                while not controlador._entrada.empty():
                    yield controlador._entrada.get_nowait()

            await controlador.live.enviar_audio(controlador._live_session, entrada(), 16000)
            await controlador.live.procesar_mensaje(controlador._live_session, types.LiveServerMessage(
                tool_call=types.LiveServerToolCall(function_calls=[
                    types.FunctionCall(id="abandono", name="abandonar_gestion_reserva", args={}),
                ]),
            ), **callbacks)
            await controlador.live.procesar_mensaje(controlador._live_session, types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(
                        data=b"despedida", mime_type="audio/pcm;rate=24000",
                    ))]),
                    output_transcription=types.Transcription(text="Hasta pronto", finished=True),
                    turn_complete=True,
                ),
            ), **callbacks)
            controlador.orchestrator.procesar_function_call.assert_not_awaited()
            controlador.orchestrator.registrar_turno_asistente.assert_not_called()
            self.assertEqual(audios, [])
            self.assertFalse(controlador._escuchando_usuario)
            self.assertTrue(controlador._esperando_transcripcion_final)
            self.assertFalse(controlador._ignorar_transcripciones_hasta_nueva_voz)
            recuperacion = controlador._timeout_audio_incomprensible_task
            await controlador.live.procesar_mensaje(controlador._live_session, types.LiveServerMessage(
                server_content=types.LiveServerContent(turn_complete=True),
            ), **callbacks)
            self.assertIs(controlador._timeout_audio_incomprensible_task, recuperacion)
            await controlador._timeout_audio_incomprensible_task
            self.assertFalse(controlador._escuchando_usuario)
            self.assertFalse(controlador._esperando_transcripcion_final)
            self.assertIsNone(controlador._timeout_respuesta_task)
            self.assertTrue(controlador._ignorar_transcripciones_hasta_nueva_voz)
            textos = [c.kwargs["text"] for c in controlador._live_session.send_realtime_input.await_args_list
                      if "text" in c.kwargs]
            self.assertEqual(textos, [
                "El cliente no ha dado una respuesta comprensible. Di exactamente: "
                "'Perdona, no te he entendido. ¿Puedes repetírmelo, por favor?'"
            ])
            await controlador.live.procesar_mensaje(controlador._live_session, types.LiveServerMessage(
                server_content=types.LiveServerContent(input_transcription=types.Transcription(
                    text="final tardío", finished=True,
                )),
            ), **callbacks)
            controlador.orchestrator.registrar_turno_cliente.assert_not_called()
            controlador.orchestrator.procesar_function_call.assert_not_awaited()
            await controlador.live.procesar_mensaje(controlador._live_session, types.LiveServerMessage(
                server_content=types.LiveServerContent(
                    model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(
                        data=b"peticion de repeticion", mime_type="audio/pcm;rate=24000",
                    ))]),
                    output_transcription=types.Transcription(
                        text="Perdona, no te he entendido. ¿Puedes repetírmelo, por favor?", finished=True,
                    ),
                    turn_complete=True,
                ),
            ), **callbacks)
            self.assertEqual(audios, [b"peticion de repeticion"])
        finally:
            controlador.detener()

    async def test_fin_llamada_cancela_margen_sin_pedir_repeticion(self):
        controlador = self.crear_controlador_parcial()
        controlador._live_session = AsyncMock()
        controlador._esperando_transcripcion_final = True
        controlador._on_input_unrecognized()
        recuperacion = controlador._timeout_audio_incomprensible_task
        # La tarea ya está esperando cuando llega el cierre de Twilio.
        await asyncio.sleep(0)
        controlador.detener()
        with self.assertRaises(asyncio.CancelledError):
            await recuperacion
        controlador._live_session.send_realtime_input.assert_not_awaited()
        self.assertIsNone(controlador._timeout_audio_incomprensible_task)

    async def test_transcripcion_parcial_cancela_espera_sin_cerrar_turno(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        timeout_respuesta = MagicMock(done=MagicMock(return_value=False))
        timeout_incomprensible = MagicMock(done=MagicMock(return_value=False))
        controlador._timeout_respuesta_task = timeout_respuesta
        controlador._timeout_audio_incomprensible_task = timeout_incomprensible
        controlador.orchestrator = MagicMock()

        tarea_limite = MagicMock(done=MagicMock(return_value=False))

        def crear_tarea(corutina):
            corutina.close()
            return tarea_limite

        with patch("alchify.telephony.live.asyncio.create_task", side_effect=crear_tarea):
            await controlador._on_input_transcription("Quería reservar", False)

        timeout_respuesta.cancel.assert_called_once()
        timeout_incomprensible.cancel.assert_called_once()
        self.assertTrue(controlador._texto_detectado_en_turno)
        self.assertIs(controlador._timeout_intervencion_task, tarea_limite)
        self.assertTrue(controlador._escuchando_usuario)
        controlador.orchestrator.registrar_turno_cliente.assert_not_called()

    async def test_audio_sin_texto_pide_repeticion(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = False
        controlador._esperando_transcripcion_final = True
        controlador._turno_escucha = 3
        controlador._live_session = AsyncMock()

        with patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()):
            await controlador._reintentar_si_audio_incomprensible(3)

        controlador._live_session.send_realtime_input.assert_awaited_once()
        self.assertFalse(controlador._escuchando_usuario)
        self.assertFalse(controlador._esperando_transcripcion_final)
        self.assertTrue(controlador._ignorar_transcripciones_hasta_nueva_voz)

    async def test_final_tardio_se_descarta_aunque_microfono_ya_este_abierto(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._ignorar_transcripciones_hasta_nueva_voz = True
        controlador.orchestrator = MagicMock()

        await controlador._on_input_transcription("respuesta del turno anterior", True)

        controlador.orchestrator.registrar_turno_cliente.assert_not_called()
        self.assertTrue(controlador._escuchando_usuario)

    async def test_nueva_voz_permite_transcripciones_tras_un_timeout(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._ignorar_transcripciones_hasta_nueva_voz = True

        with patch("alchify.telephony.live.asyncio.create_task") as crear_tarea:
            crear_tarea.side_effect = lambda corutina: (corutina.close() or MagicMock())
            await controlador._on_input_activity("start")

        self.assertFalse(controlador._ignorar_transcripciones_hasta_nueva_voz)

    async def test_limite_de_intervencion_procesa_lo_entendido(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._turno_escucha = 4
        controlador._texto_detectado_en_turno = True
        controlador._live_session = AsyncMock()

        with patch("alchify.telephony.live.asyncio.sleep", new=AsyncMock()):
            await controlador._limitar_intervencion(4)

        controlador._live_session.send_realtime_input.assert_awaited_once()
        texto = controlador._live_session.send_realtime_input.await_args.kwargs["text"]
        self.assertIn("Responde ahora", texto)
        self.assertIn("No inventes ningún dato", texto)
        self.assertFalse(controlador._escuchando_usuario)

    async def test_reapertura_cancela_el_timeout_del_turno_anterior(self):
        controlador = self.crear_controlador_parcial()
        controlador._live_session = object()
        controlador._timeout_respuesta_task = MagicMock(done=MagicMock(return_value=False))
        nueva_tarea = MagicMock()

        def crear_tarea(corutina):
            corutina.close()
            return nueva_tarea

        with patch("alchify.telephony.live.asyncio.create_task", side_effect=crear_tarea):
            controlador._habilitar_escucha_usuario()

        self.assertTrue(controlador._timeout_respuesta_task is nueva_tarea)

    async def test_encola_inicio_de_actividad_al_abrir_microfono(self):
        controlador = self.crear_controlador_parcial()
        controlador._live_session = object()

        def crear_tarea(corutina):
            corutina.close()
            return MagicMock()

        with patch(
            "alchify.telephony.live.asyncio.create_task",
            side_effect=crear_tarea,
        ):
            controlador._habilitar_escucha_usuario()

        self.assertIs(await controlador._entrada.get(), AUDIO_STREAM_START)

    async def test_accion_terminal_espera_audio_antes_del_mark(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_salida.convertir.return_value = [b"a" * 160]
        call_mock = MagicMock()
        call_mock.name = "crear_reserva"
        resp_mock = MagicMock()
        resp_mock.response = {"exito": True}

        with patch.object(Config, "COLGAR_LLAMADA", True):
            await controlador._on_tool_response(call_mock, resp_mock)
        controlador._on_turn_complete()
        self.assertTrue(controlador._salida.empty())

        with patch("alchify.telephony.live.es_silencio_mulaw", return_value=False):
            await controlador._on_audio(b"pcm")
        controlador._on_turn_complete()

        self.assertEqual(await controlador._salida.get(), (0, b"a" * 160))
        generacion, marca = await controlador._salida.get()
        self.assertEqual(generacion, 0)
        self.assertIsNotNone(marca)

    async def test_gestiones_terminales_no_cuelgan_por_defecto(self):
        for tool_name in ("crear_reserva", "modificar_reserva", "cancelar_reserva"):
            with self.subTest(tool_name=tool_name):
                controlador = self.crear_controlador_parcial()
                call_mock = MagicMock(name=tool_name)
                call_mock.name = tool_name
                resp_mock = MagicMock()
                resp_mock.response = {"exito": True}

                with patch.object(Config, "COLGAR_LLAMADA", False):
                    await controlador._on_tool_response(call_mock, resp_mock)

                self.assertIsNone(controlador._accion_final)
                self.assertFalse(controlador._cuelgue_pendiente)
                self.assertFalse(controlador._esperando_despedida)
                self.assertEqual(controlador._historial_estado, "completada")

    async def test_gestiones_terminales_cuelgan_cuando_se_activa(self):
        for tool_name in ("crear_reserva", "modificar_reserva", "cancelar_reserva"):
            with self.subTest(tool_name=tool_name):
                controlador = self.crear_controlador_parcial()
                call_mock = MagicMock(name=tool_name)
                call_mock.name = tool_name
                resp_mock = MagicMock()
                resp_mock.response = {"exito": True}

                with patch.object(Config, "COLGAR_LLAMADA", True):
                    await controlador._on_tool_response(call_mock, resp_mock)

                self.assertEqual(controlador._accion_final, "colgar")
                self.assertTrue(controlador._cuelgue_pendiente)
                self.assertTrue(controlador._esperando_despedida)
                self.assertEqual(controlador._historial_estado, "completada")

    async def test_gestion_terminal_fallida_no_completa_la_llamada(self):
        controlador = self.crear_controlador_parcial()
        call_mock = MagicMock()
        call_mock.name = "crear_reserva"
        resp_mock = MagicMock()
        resp_mock.response = {"exito": False}

        with patch.object(Config, "COLGAR_LLAMADA", False):
            await controlador._on_tool_response(call_mock, resp_mock)

        self.assertEqual(controlador._historial_estado, "en_curso")
        self.assertFalse(controlador._cuelgue_pendiente)

    def test_gestion_completada_no_se_degrada_por_desconexion_o_error(self):
        controlador = self.crear_controlador_parcial()
        controlador._historial_estado = "completada"

        controlador._clasificar_historial_pendiente("abandonada")
        controlador._clasificar_historial_pendiente("error")

        self.assertEqual(controlador._historial_estado, "completada")

    def test_llamada_sin_gestion_confirmada_si_se_clasifica_como_abandonada(self):
        controlador = self.crear_controlador_parcial()

        controlador._clasificar_historial_pendiente("abandonada")

        self.assertEqual(controlador._historial_estado, "abandonada")

    async def test_finalizar_historial_persiste_gestion_confirmada_como_completada(self):
        controlador = self.crear_controlador_parcial()
        controlador.historial = MagicMock()
        controlador.llamada_id = 42
        controlador._historial_finalizado = False
        controlador._historial_estado = "completada"
        controlador._latencia_saludo_inicial_s = 0.5
        controlador._latencias_turno_s = [0.8]
        controlador._runtime_tracking_registered = False
        controlador._economics_recorder = None

        await controlador.finalizar_historial()

        self.assertEqual(
            controlador.historial.finalizar_llamada.call_args.kwargs["estado"],
            "completada",
        )

    async def test_registra_transcripcion_fragmentada_de_alchi(self):
        controlador = self.crear_controlador_parcial()

        await controlador._on_output_transcription("Reserva ", False)
        await controlador._on_output_transcription("confirmada.", True)

        controlador.log.assert_called_once_with("[LIVE] Asistente: 'Reserva confirmada.'")

    async def test_mark_confirmado_cierra_llamada(self):
        controlador = self.crear_controlador_parcial()
        controlador._cuelgue_pendiente = True

        await controlador.procesar_evento_twilio({"event": "mark", "mark": {"name": "alchi-fin-stream-1"}})

        self.assertFalse(controlador.activo)
        self.assertTrue(controlador.ws.application_state.cuelgue_requerido)

    async def test_cuelgue_del_bot_marca_historial_completado(self):
        controlador = self.crear_controlador_parcial()

        await controlador._colgar()

        self.assertEqual(controlador._historial_estado, "completada")
        self.assertTrue(controlador._cierre_confirmado)

    async def test_tool_response_transferir_marca_accion_final(self):
        controlador = self.crear_controlador_parcial()
        call_mock = MagicMock()
        call_mock.name = "transferir_a_camarero"
        resp_mock = MagicMock()
        resp_mock.response = {"exito": True}

        await controlador._on_tool_response(call_mock, resp_mock)

        self.assertEqual(controlador._accion_final, "transferir")
        self.assertTrue(controlador._cuelgue_pendiente)
        self.assertTrue(controlador._esperando_despedida)

    async def test_colgar_marca_transferida_cuando_accion_es_transferir(self):
        controlador = self.crear_controlador_parcial()
        controlador._accion_final = "transferir"

        with patch("alchify.telephony.live.Config") as config_mock:
            config_mock.TRANSFER_PHONE_NUMBER = "+34600111222"
            await controlador._colgar()

        self.assertEqual(controlador._historial_estado, "transferida")
        self.assertEqual(controlador._transferida_a, "+34600111222")
        self.assertTrue(controlador._cierre_confirmado)

    async def test_interrupcion_del_proveedor_no_cuelga_durante_transferencia(self):
        controlador = self.crear_controlador_parcial()
        controlador._cuelgue_pendiente = True
        controlador._accion_final = "transferir"
        controlador._colgar = AsyncMock()

        await controlador._on_interrupted()

        controlador._colgar.assert_not_awaited()

    async def test_transcripcion_final_cierra_entrada_y_descarta_audio_pendiente(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador._entrada.put_nowait(b"audio-pendiente")
        controlador.orchestrator = MagicMock()
        controlador.orchestrator.reserva_activa = False
        controlador.orchestrator.debe_retener_audio_proximo_turno.return_value = False

        await controlador._on_input_transcription("A nombre de María.", True)

        self.assertFalse(controlador._escuchando_usuario)
        self.assertTrue(controlador._entrada.empty())

    async def test_necesidad_de_accesibilidad_no_sustituye_la_respuesta_del_modelo(self):
        controlador = self.crear_controlador_parcial()
        controlador._escuchando_usuario = True
        controlador.restaurant.specific_instructions = "El equipo del restaurante debe confirmarlo."
        controlador.orchestrator = MagicMock()
        controlador.orchestrator.debe_retener_audio_proximo_turno.return_value = False
        text = "Somos tres adultos, vienen tres bebés con carrito y una persona en silla de ruedas."

        await controlador._on_input_transcription(text, True)

        controlador.orchestrator.registrar_turno_cliente.assert_called_once_with(text)
        controlador.live.sustituir_siguiente_respuesta.assert_not_called()

    async def test_handler_ignora_start_duplicado_y_reenvia_media(self):
        payload = base64.b64encode(b"\xff" * 160).decode("ascii")
        ws = AsyncMock()
        ws.receive_text.side_effect = [
            json.dumps({
                "event": "start",
                "start": {
                    "streamSid": "stream-1",
                    "callSid": "CA" + "1" * 32,
                    "customParameters": {"telefono": "+34600000000"},
                },
            }),
            json.dumps({
                "event": "start",
                "start": {"streamSid": "stream-2"},
            }),
            json.dumps({"event": "media", "media": {"payload": payload}}),
            json.dumps({"event": "stop"}),
        ]
        controlador = object.__new__(ControladorTelefoniaLive)
        controlador.orchestrator = MagicMock()
        controlador.gestor = MagicMock()
        controlador.activo = True
        controlador.ejecutar = AsyncMock(return_value=None)
        controlador.recibir_mulaw = MagicMock()
        controlador.log = MagicMock()
        controlador._mark_nombre = "alchi-fin-stream-1"

        def _detener():
            controlador.activo = False
        controlador.detener = MagicMock(side_effect=_detener)
        controlador.finalizar_historial = AsyncMock()
        controlador.obtener_log_conversacion = MagicMock(return_value="")
        call_logger = MagicMock()

        with patch(
            "alchify.telephony.live.ControladorTelefoniaLive",
            return_value=controlador,
        ), patch(
            "alchify.telephony.live.get_call_logger",
            return_value=call_logger,
        ), patch("alchify.telephony.live.close_call_logger"):
            await gestionar_media_live(ws, None, "carta", "horario", logger=MagicMock())

        controlador.recibir_mulaw.assert_called_once_with(b"\xff" * 160)
        controlador.detener.assert_called()
        self.assertEqual(controlador.gestor.servicio.db.voice_call_sid, "CA" + "1" * 32)

    async def test_handler_gestiona_desconexiones_limpiamente(self):
        ws = AsyncMock()
        ws.receive_text.side_effect = [
            json.dumps({
                "event": "start",
                "start": {
                    "streamSid": "stream-error",
                    "customParameters": {"telefono": "+34600000000"},
                },
            }),
            RuntimeError("WebSocket is not connected"),
        ]
        controlador = MagicMock()
        controlador.activo = True
        controlador.ejecutar = AsyncMock(return_value=None)
        controlador.finalizar_historial = AsyncMock()
        call_logger = MagicMock()

        with patch(
            "alchify.telephony.live.ControladorTelefoniaLive",
            return_value=controlador,
        ), patch(
            "alchify.telephony.live.get_call_logger",
            return_value=call_logger,
        ), patch("alchify.telephony.live.close_call_logger"):
            await gestionar_media_live(ws, None, "carta", "horario", logger=MagicMock())

        controlador.detener.assert_called()


class TestTelefoniaLiveLogging(unittest.TestCase):
    def test_formatea_el_log_como_instante_utc_explicito(self):
        formatter = telefonia_logger._RestaurantTimeFormatter(
            "[%(asctime)s] %(message)s",
            datefmt="%H:%M:%S",
        )
        record = logging.makeLogRecord({"msg": "prueba", "levelno": logging.INFO})
        record.created = datetime(2026, 8, 19, 22, 34, tzinfo=timezone.utc).timestamp()

        self.assertEqual(formatter.format(record), "[2026-08-19T22:34:00.000Z] prueba")

    def test_logger_por_llamada_conserva_el_log_crudo(self):
        logger = telefonia_logger.get_call_logger(
            "+34600111222",
            "2026-07-24_12-00-00",
        )
        logger.info("[LIVE] Usuario: 'quiero reservar'")
        logger.info("[LIVE] Asistente: '¿Para qué fecha?'")
        contenido = telefonia_logger.obtener_log_crudo(logger)
        telefonia_logger.close_call_logger(logger)

        self.assertIn("quiero reservar", contenido)
        self.assertIn("¿Para qué fecha?", contenido)


if __name__ == "__main__":
    unittest.main()
