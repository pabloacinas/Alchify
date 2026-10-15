import unittest

from alchify.telephony.transfer import construir_twiml_transferencia


class TestConstruirTwimlTransferencia(unittest.TestCase):
    def test_incluye_numero_caller_id_y_timeout(self):
        twiml = construir_twiml_transferencia(
            "+34600111222", caller_id="+34900000000", timeout=20, anuncio="Un momento."
        )

        self.assertIn("<Number>+34600111222</Number>", twiml)
        self.assertIn('callerId="+34900000000"', twiml)
        self.assertIn('timeout="20"', twiml)
        self.assertIn("Un momento.", twiml)

    def test_incluye_action_url_cuando_se_proporciona(self):
        twiml = construir_twiml_transferencia(
            "+34600111222", action_url="https://demo.ngrok.io/voice/transfer-status"
        )

        self.assertIn('action="https://demo.ngrok.io/voice/transfer-status"', twiml)
        self.assertIn('method="POST"', twiml)

    def test_escapa_caracteres_especiales(self):
        twiml = construir_twiml_transferencia("+34600111222", anuncio="Espera & no cuelgues")

        self.assertIn("Espera &amp; no cuelgues", twiml)


if __name__ == "__main__":
    unittest.main()
