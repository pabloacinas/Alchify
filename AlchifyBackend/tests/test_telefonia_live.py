import asyncio
import base64
import json
import logging
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from alchify.telephony.audio import LiveToTwilioAudio, TwilioToLiveAudio, es_silencio_mulaw
from alchify.telephony.live import (
    ControladorTelefoniaLive,
    gestionar_media_live,
)
from alchify.telephony import logger as telefonia_logger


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
        controlador._generacion_audio = 0
        controlador._transcripcion_salida = []
        controlador._cuelgue_pendiente = False
        controlador._esperando_despedida = False
        controlador._audio_terminal_iniciado = False
        controlador._silencio_final_pendiente = []
        controlador._frames_audio_final_enviados = 0
        controlador._saludo_completado = True
        controlador._escuchando_usuario = False
        controlador._turno_audio_emitido = False
        controlador._contador_marcas_escucha = 0
        controlador._marca_escucha_pendiente = None
        controlador._mark_enviado = False
        controlador._mark_nombre = "alchi-fin-stream-1"
        controlador._marca_final_enviada_en = None
        controlador._cierre_confirmado = False
        controlador._finalizada_en = None
        controlador._historial_estado = "en_curso"
        controlador._timeout_cuelgue_task = None
        controlador._inicio_llamada = 0
        controlador._primer_frame_enviado = False
        controlador._tool_response_at = None
        controlador._turno_iniciado_en = None
        controlador.historial = None
        controlador.llamada_id = None
        controlador.call_sid = "CA123"
        controlador._accion_final = None
        controlador._transferida_a = None
        controlador._log_conversacion = []
        controlador.restaurant = MagicMock(assistant_name="Alchi")
        controlador.activo = True
        controlador.log = MagicMock()
        return controlador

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

    async def test_accion_terminal_espera_audio_antes_del_mark(self):
        controlador = self.crear_controlador_parcial()
        controlador._codec_salida.convertir.return_value = [b"a" * 160]
        call_mock = MagicMock()
        call_mock.name = "crear_reserva"
        resp_mock = MagicMock()
        resp_mock.response = {"exito": True}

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
        controlador = object.__new__(ControladorTelefoniaLive)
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
    def test_formatea_el_log_en_hora_de_madrid(self):
        formatter = telefonia_logger._RestaurantTimeFormatter(
            "[%(asctime)s] %(message)s",
            datefmt="%H:%M:%S",
        )
        record = logging.makeLogRecord({"msg": "prueba", "levelno": logging.INFO})
        record.created = datetime(2026, 8, 19, 22, 34, tzinfo=timezone.utc).timestamp()

        self.assertEqual(formatter.format(record), "[00:34:00] prueba")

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
