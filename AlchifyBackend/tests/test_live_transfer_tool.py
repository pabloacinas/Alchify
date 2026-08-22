import unittest
from unittest.mock import MagicMock, patch

from alchify.voice.live.tools import ejecutar_herramienta_live, obtener_herramientas_live


class TestHerramientaTransferirACamarero(unittest.TestCase):
    def setUp(self):
        self.gestor = MagicMock()

    def test_no_se_declara_si_la_transferencia_esta_deshabilitada(self):
        with patch("alchify.voice.live.tools.Config") as config_mock:
            config_mock.TRANSFER_ENABLED = False
            nombres = [d.name for d in obtener_herramientas_live()[0].function_declarations]

        self.assertNotIn("transferir_a_camarero", nombres)

    def test_se_declara_si_la_transferencia_esta_habilitada(self):
        with patch("alchify.voice.live.tools.Config") as config_mock:
            config_mock.TRANSFER_ENABLED = True
            nombres = [d.name for d in obtener_herramientas_live()[0].function_declarations]

        self.assertIn("transferir_a_camarero", nombres)

    def test_declara_la_confirmacion_previa_obligatoria(self):
        with patch("alchify.voice.live.tools.Config") as config_mock:
            config_mock.TRANSFER_ENABLED = True
            declaracion = next(
                d for d in obtener_herramientas_live()[0].function_declarations
                if d.name == "transferir_a_camarero"
            )

        self.assertIn("Antes de usarla, DEBES preguntar", declaracion.description)
        self.assertIn("después de que le hayas preguntado", declaracion.parameters_json_schema["properties"]["confirmado_por_cliente"]["description"])

    def test_exige_confirmacion_del_cliente_antes_de_transferir(self):
        resultado = ejecutar_herramienta_live(
            "transferir_a_camarero", {"motivo": "queja", "confirmado_por_cliente": False}, self.gestor
        )

        self.assertFalse(resultado["exito"])

    def test_devuelve_error_si_la_transferencia_esta_deshabilitada(self):
        with patch("alchify.voice.live.tools.Config") as config_mock:
            config_mock.TRANSFER_ENABLED = False
            resultado = ejecutar_herramienta_live(
                "transferir_a_camarero",
                {"motivo": "queja", "confirmado_por_cliente": True},
                self.gestor,
            )

        self.assertFalse(resultado["exito"])
        self.assertIn("mensaje_cliente", resultado)

    def test_exito_cuando_esta_habilitada_y_confirmada(self):
        with patch("alchify.voice.live.tools.Config") as config_mock:
            config_mock.TRANSFER_ENABLED = True
            resultado = ejecutar_herramienta_live(
                "transferir_a_camarero",
                {"motivo": "queja", "confirmado_por_cliente": True},
                self.gestor,
            )

        self.assertTrue(resultado["exito"])


if __name__ == "__main__":
    unittest.main()
