import asyncio
import base64
import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from ServidorTelefonia.telefonia_audio import LiveToTwilioAudio, TwilioToLiveAudio
from ServidorTelefonia.telefonia_live import (
    ControladorTelefoniaLive,
    _normalizar_saludo,
    gestionar_media_live,
)
from ServidorTelefonia import telefonia_logger


class TestTelefoniaLiveAudio(unittest.TestCase):
    def test_normaliza_saludo_para_validar_transcripcion_live(self):
        esperado = "Hola, soy Alchi. ¿En qué puedo ayudarte?"
        transcrito = "¡Hola soy Alchi! En que puedo ayudarte"

        self.assertEqual(_normalizar_saludo(esperado), _normalizar_saludo(transcrito))
        self.assertNotEqual(
            _normalizar_saludo(esperado),
            _normalizar_saludo("Hola Alchi, soy Gemini. ¿En qué puedo ayudarte?"),
        )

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


class TestControladorTelefoniaLive(unittest.IsolatedAsyncioTestCase):
    def crear_controlador_parcial(self):
        controlador = object.__new__(ControladorTelefoniaLive)
        controlador.ws = AsyncMock()
        controlador.stream_sid = "stream-1"
        controlador.telefono = "+34600000000"
        controlador._send_lock = asyncio.Lock()
        controlador._entrada = asyncio.Queue()
        controlador._salida = asyncio.Queue()
        controlador._codec_salida = MagicMock()
        controlador._generacion_audio = 0
        controlador._transcripcion_salida = []
        controlador._cuelgue_pendiente = False
        controlador._audio_terminal_iniciado = False
        controlador._mark_enviado = False
        controlador._mark_nombre = "alchi-fin-stream-1"
        controlador._timeout_cuelgue_task = None
        controlador._inicio_llamada = 0
        controlador._primer_frame_enviado = False
        controlador._tool_response_at = None
        controlador.activo = True
        controlador.log = MagicMock()
        controlador.saludo_mulaw = None
        return controlador

    async def test_saludo_cacheado_se_encola_inmediatamente(self):
        controlador = self.crear_controlador_parcial()
        controlador.saludo_mulaw = b"\xff" * 320

        encolado = controlador._encolar_saludo_cacheado()

        self.assertTrue(encolado)
        self.assertEqual(await controlador._salida.get(), (0, b"\xff" * 160))
        self.assertEqual(await controlador._salida.get(), (0, b"\xff" * 160))
        controlador.log.assert_called_once_with(
            "[LIVE] Saludo nativo cacheado enviado a Twilio."
        )

    async def test_barge_in_vacia_audio_y_envia_clear(self):
        controlador = self.crear_controlador_parcial()
        controlador._salida.put_nowait((0, b"frame-antiguo"))

        await controlador._on_interrupted()

        self.assertEqual(controlador._generacion_audio, 1)
        self.assertTrue(controlador._salida.empty())
        controlador._codec_salida.reset.assert_called_once_with()
        mensaje = json.loads(controlador.ws.send_text.await_args.args[0])
        self.assertEqual(mensaje, {"event": "clear", "streamSid": "stream-1"})

    async def test_audio_live_se_encola_con_generacion_actual(self):
        controlador = self.crear_controlador_parcial()
        controlador._generacion_audio = 3
        controlador._codec_salida.convertir.return_value = [b"a" * 160, b"b" * 160]

        await controlador._on_audio(b"pcm")

        self.assertEqual(await controlador._salida.get(), (3, b"a" * 160))
        self.assertEqual(await controlador._salida.get(), (3, b"b" * 160))

    async def test_accion_terminal_espera_audio_antes_del_mark(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_salida.convertir.return_value = [b"a" * 160]
        respuesta = MagicMock(
            response={
                "texto": "Reserva confirmada. Hasta pronto.",
                "accion": "RESERVA_CONFIRMADA",
            },
        )

        controlador._on_tool_response(MagicMock(), respuesta)
        controlador._on_turn_complete()
        self.assertTrue(controlador._salida.empty())

        await controlador._on_audio(b"pcm")
        controlador._on_turn_complete()

        self.assertEqual(await controlador._salida.get(), (0, b"a" * 160))
        generacion, marca = await controlador._salida.get()
        self.assertEqual(generacion, 0)
        self.assertIsNotNone(marca)

    async def test_registra_transcripcion_fragmentada_de_alchi(self):
        controlador = self.crear_controlador_parcial()

        controlador._on_output_transcription("Reserva ", False)
        controlador._on_output_transcription("confirmada.<ctrl46>", False)
        controlador._on_turn_complete()

        controlador.log.assert_called_once_with("[LIVE] Alchi: 'Reserva confirmada.'")

    async def test_mark_confirmado_cierra_websocket(self):
        controlador = self.crear_controlador_parcial()
        controlador._cuelgue_pendiente = True

        confirmado = await controlador.confirmar_mark("alchi-fin-stream-1")

        self.assertTrue(confirmado)
        self.assertFalse(controlador.activo)
        controlador.ws.close.assert_awaited_once_with(code=1000)

    async def test_handler_ignora_start_duplicado_y_reenvia_media(self):
        payload = base64.b64encode(b"\xff" * 160).decode("ascii")
        ws = AsyncMock()
        ws.receive_text.side_effect = [
            json.dumps({
                "event": "start",
                "start": {
                    "streamSid": "stream-1",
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
        controlador = MagicMock()
        controlador.ejecutar = AsyncMock(return_value=None)
        call_logger = MagicMock()

        with patch(
            "ServidorTelefonia.telefonia_live.ControladorTelefoniaLive",
            return_value=controlador,
        ) as constructor, patch(
            "ServidorTelefonia.telefonia_live.get_call_logger",
            return_value=call_logger,
        ), patch("ServidorTelefonia.telefonia_live.close_call_logger"):
            await gestionar_media_live(ws, None, "carta", "horario", logger=MagicMock())

        constructor.assert_called_once()
        controlador.recibir_mulaw.assert_called_once_with(b"\xff" * 160)
        controlador.detener.assert_called_once_with()
        self.assertGreaterEqual(ws.close.await_count, 1)

    async def test_handler_no_relanza_error_ya_registrado_por_vigilante(self):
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
        controlador.ejecutar = AsyncMock(side_effect=ValueError("fallo Live"))
        call_logger = MagicMock()

        with patch(
            "ServidorTelefonia.telefonia_live.ControladorTelefoniaLive",
            return_value=controlador,
        ), patch(
            "ServidorTelefonia.telefonia_live.get_call_logger",
            return_value=call_logger,
        ), patch("ServidorTelefonia.telefonia_live.close_call_logger"):
            await gestionar_media_live(ws, None, "carta", "horario", logger=MagicMock())

        call_logger.exception.assert_called_once()
        self.assertIn("fallo Live", call_logger.exception.call_args.args[0])


class TestTelefoniaLiveLogging(unittest.TestCase):
    def test_logger_por_llamada_escribe_archivo(self):
        with tempfile.TemporaryDirectory() as logs_dir:
            with patch.object(telefonia_logger, "LOGS_DIR", logs_dir):
                logger = telefonia_logger.get_call_logger(
                    "+34600111222",
                    "2026-07-24_12-00-00",
                )
                logger.info("[LIVE] Usuario: 'quiero reservar'")
                logger.info("[LIVE] Alchi: '¿Para qué fecha?'")
                telefonia_logger.close_call_logger(logger)

            log_path = os.path.join(
                logs_dir,
                "+34600111222_2026-07-24_12-00-00.log",
            )
            self.assertTrue(os.path.exists(log_path))
            with open(log_path, "r", encoding="utf-8") as log_file:
                contenido = log_file.read()
            self.assertIn("quiero reservar", contenido)
            self.assertIn("¿Para qué fecha?", contenido)


if __name__ == "__main__":
    unittest.main()