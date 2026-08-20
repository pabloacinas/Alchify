import unittest
from unittest.mock import MagicMock, patch

from alchify.telephony.transfer import construir_twiml_transferencia, redirigir_llamada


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


class TestRedirigirLlamada(unittest.TestCase):
    def test_devuelve_false_sin_call_sid_o_numero(self):
        with patch("alchify.telephony.transfer.Config") as config_mock:
            config_mock.TRANSFER_PHONE_NUMBER = ""
            config_mock.TWILIO_ACCOUNT_SID = "AC"
            config_mock.TWILIO_AUTH_TOKEN = "token"

            self.assertFalse(redirigir_llamada("CA123"))
            self.assertFalse(redirigir_llamada(""))

    def test_invoca_twilio_client_update_con_el_call_sid(self):
        cliente_mock = MagicMock()
        with patch("alchify.telephony.transfer.Config") as config_mock, \
             patch("twilio.rest.Client", return_value=cliente_mock):
            config_mock.TRANSFER_PHONE_NUMBER = "+34600111222"
            config_mock.TWILIO_ACCOUNT_SID = "AC"
            config_mock.TWILIO_AUTH_TOKEN = "token"
            config_mock.TRANSFER_CALLER_ID = "+34900000000"
            config_mock.TRANSFER_TIMEOUT_SECONDS = 25

            resultado = redirigir_llamada("CA123")

        self.assertTrue(resultado)
        cliente_mock.calls.assert_called_once_with("CA123")
        cliente_mock.calls.return_value.update.assert_called_once()

    def test_devuelve_false_si_twilio_lanza_excepcion(self):
        cliente_mock = MagicMock()
        cliente_mock.calls.return_value.update.side_effect = RuntimeError("boom")
        with patch("alchify.telephony.transfer.Config") as config_mock, \
             patch("twilio.rest.Client", return_value=cliente_mock):
            config_mock.TRANSFER_PHONE_NUMBER = "+34600111222"
            config_mock.TWILIO_ACCOUNT_SID = "AC"
            config_mock.TWILIO_AUTH_TOKEN = "token"
            config_mock.TRANSFER_CALLER_ID = "+34900000000"
            config_mock.TRANSFER_TIMEOUT_SECONDS = 25

            resultado = redirigir_llamada("CA123")

        self.assertFalse(resultado)


if __name__ == "__main__":
    unittest.main()
