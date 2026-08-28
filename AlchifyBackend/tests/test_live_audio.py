import unittest

from alchify.config import Config
from alchify.voice.live.audio import crear_blob_pcm, iterar_frames_pcm, tamano_frame_pcm
from alchify.voice.live.client import crear_configuracion_live
from alchify.voice.live.tools import obtener_herramientas_live


class TestLiveAudio(unittest.TestCase):
    def test_frame_entrada_20_ms(self):
        self.assertEqual(tamano_frame_pcm(Config.LIVE_INPUT_SAMPLE_RATE, 20), 640)

    def test_divide_frames_y_conserva_parcial(self):
        frames = list(iterar_frames_pcm(b"\0" * 1300, 16000, 20))
        self.assertEqual([len(frame) for frame in frames], [640, 640, 20])

    def test_puede_descartar_frame_parcial(self):
        frames = list(iterar_frames_pcm(b"\0" * 700, 16000, 20, incluir_parcial=False))
        self.assertEqual([len(frame) for frame in frames], [640])

    def test_blob_pcm_incluye_sample_rate(self):
        blob = crear_blob_pcm(b"\0" * 640, 16000)
        self.assertEqual(blob.mime_type, "audio/pcm;rate=16000")
        self.assertEqual(blob.data, b"\0" * 640)

    def test_blob_pcm_rechaza_muestra_incompleta(self):
        with self.assertRaises(ValueError):
            crear_blob_pcm(b"\0", 16000)

    def test_configuracion_live_solo_responde_audio(self):
        herramientas = obtener_herramientas_live()
        config = crear_configuracion_live("Eres Alchi.", tools=herramientas)

        self.assertEqual(config.response_modalities, ["AUDIO"])
        self.assertEqual(config.speech_config.language_code, Config.LIVE_LANGUAGE)
        self.assertEqual(
            config.speech_config.voice_config.prebuilt_voice_config.voice_name,
            Config.LIVE_VOICE_NAME,
        )
        self.assertEqual(
            config.tools[0].function_declarations[0].name,
            "comprobar_disponibilidad",
        )
        self.assertTrue(config.session_resumption.transparent)

    def test_herramientas_exponen_preparacion_y_confirmacion_sin_booleano(self):
        declaraciones = obtener_herramientas_live()[0].function_declarations

        por_nombre = {declaracion.name: declaracion for declaracion in declaraciones}
        self.assertIn("preparar_reserva", por_nombre)
        self.assertIn("confirmar_modificacion", por_nombre)
        self.assertIn("abandonar_gestion_reserva", por_nombre)
        self.assertNotIn("crear_reserva", por_nombre)
        schema = por_nombre["confirmar_reserva"].parameters_json_schema
        self.assertEqual(schema["required"], ["proposal_id"])
        self.assertNotIn("datos_confirmados", schema["properties"])


if __name__ == "__main__":
    unittest.main()
