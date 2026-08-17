"""Protecciones de confirmación y notificaciones para reservas por voz."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from alchify.voice.live.tools import ejecutar_herramienta_live


class TestLiveReservationConfirmation(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.gestor = SimpleNamespace(servicio=SimpleNamespace(db=self.db))

    def test_cancel_does_not_execute_without_explicit_confirmation(self):
        result = ejecutar_herramienta_live("cancelar_reserva", {"codigo": "1234"}, self.gestor)

        self.assertFalse(result["exito"])
        self.assertIn("PROHIBIDO CANCELAR", result["razon"])
        self.db.cancelar_reserva.assert_not_called()

    def test_modify_does_not_execute_without_explicit_confirmation(self):
        result = ejecutar_herramienta_live(
            "modificar_reserva",
            {"codigo": "1234", "fecha": "2026-08-20", "hora": "14:30", "personas": 2},
            self.gestor,
        )

        self.assertFalse(result["exito"])
        self.assertIn("PROHIBIDO MODIFICAR", result["razon"])
        self.db.modificar_reserva_confirmada.assert_not_called()

    @patch("alchify.messaging.service.enviar_cancelacion_async")
    def test_confirmed_cancel_sends_receipt_through_active_channel(self, send_cancellation):
        self.db.obtener_reserva_por_codigo.return_value = {"id": 7, "telefono": "684633443"}
        self.db.cancelar_reserva.return_value = True

        result = ejecutar_herramienta_live(
            "cancelar_reserva",
            {"codigo": "1234", "datos_confirmados": True},
            self.gestor,
        )

        self.assertTrue(result["exito"])
        self.db.cancelar_reserva.assert_called_once_with(7)
        send_cancellation.assert_called_once_with("684633443")


if __name__ == "__main__":
    unittest.main()
