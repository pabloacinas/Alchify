"""Protecciones de confirmación y notificaciones para reservas por voz."""

import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from alchify.config import Config
from alchify.voice.live.tools import ejecutar_herramienta_live, obtener_herramientas_live


class TestLiveReservationConfirmation(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.gestor = SimpleNamespace(servicio=SimpleNamespace(db=self.db))

    @staticmethod
    def _proxima_fecha_abierta():
        fecha = datetime.now() + timedelta(days=1)
        while fecha.weekday() in (0, 1):
            fecha += timedelta(days=1)
        return fecha.strftime("%Y-%m-%d")

    @patch("alchify.voice.live.tools._validar_fecha_y_hora")
    @patch("alchify.voice.live.tools._validar_fecha")
    def test_past_time_is_reported_before_requesting_missing_fields(self, validate_date, validate_date_time):
        validate_date.return_value = (True, datetime(2026, 8, 19))
        validate_date_time.return_value = (False, "La hora indicada para hoy ya ha transcurrido.")

        result = ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {"fecha": "2026-08-19", "hora": "22:00"},
            self.gestor,
        )

        self.assertEqual(result["estado"], "fecha_hora_pasada")
        self.assertFalse(result["reserva_valida"])
        self.assertIn("ya ha transcurrido", result["razon"])
        self.assertNotIn("mensaje_cliente", result)
        self.db.encontrar_combinacion_mesas_disponibles.assert_not_called()

    @patch("alchify.voice.live.tools._validar_fecha_y_hora")
    @patch("alchify.voice.live.tools._validar_fecha")
    def test_missing_fields_are_not_reported_as_no_availability(self, validate_date, validate_date_time):
        validate_date.return_value = (True, datetime(2026, 8, 19))
        validate_date_time.return_value = (True, "22:45")

        result = ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {"fecha": "2026-08-19", "hora": "22:45"},
            self.gestor,
        )

        self.assertEqual(result["estado"], "datos_incompletos")
        self.assertTrue(result["reserva_valida"])
        self.assertNotIn("disponible", result)
        self.assertEqual(result["datos_faltantes"], ["el número de comensales", "la ubicación en el local (comedor o terraza)"])
        self.db.encontrar_combinacion_mesas_disponibles.assert_not_called()

    @patch.object(Config, "MESSAGE_MODEL", "sms")
    @patch("alchify.messaging.service.enviar_cancelacion_async")
    def test_confirmed_cancel_programs_receipt_without_direct_send(self, send_cancellation):
        self.db.obtener_reserva_por_codigo.return_value = {
            "id": 7,
            "telefono": "684633443",
            "nombre": "Cliente Live",
        }
        self.db.cancelar_reserva.return_value = True

        result = ejecutar_herramienta_live(
            "cancelar_reserva",
            {"codigo": "1234"},
            self.gestor,
        )

        self.assertTrue(result["exito"])
        self.db.cancelar_reserva.assert_called_once_with(7, origen="voz")
        self.assertEqual(result["comprobante"]["estado"], "programado")
        send_cancellation.assert_not_called()

    @patch.object(Config, "MESSAGE_MODEL", "sms")
    @patch("alchify.messaging.service.enviar_comprobante_reserva_async")
    def test_create_uses_the_code_returned_by_repository(self, send_receipt):
        self.db.crear_reserva_confirmada.return_value = {
            "ok": True,
            "codigo_confirmacion": "654321",
        }

        result = ejecutar_herramienta_live(
            "crear_reserva",
            {
                "fecha": self._proxima_fecha_abierta(),
                "hora": "14:00",
                "personas": 2,
                "ubicacion": "1",
                "nombre": "Cliente Live",
                "telefono": "600123456",
            },
            self.gestor,
        )

        self.assertTrue(result["exito"])
        self.assertEqual(result["codigo"], "654321")
        self.assertEqual(result["comprobante"]["estado"], "programado")
        send_receipt.assert_not_called()

    def test_create_without_message_channel_does_not_announce_receipt(self):
        self.db.crear_reserva_confirmada.return_value = {
            "ok": True,
            "codigo_confirmacion": "654321",
        }

        with patch.object(Config, "MESSAGE_MODEL", "none"):
            result = ejecutar_herramienta_live(
                "crear_reserva",
                {
                    "fecha": self._proxima_fecha_abierta(),
                    "hora": "14:00",
                    "personas": 2,
                    "ubicacion": "1",
                    "nombre": "Cliente Live",
                    "telefono": "600123456",
                },
                self.gestor,
            )

        self.assertTrue(result["exito"])
        self.assertEqual(result["estado"], "confirmada")
        self.assertNotIn("comprobante", result)
        self.assertNotIn("canal", result)

    def test_search_reservation_by_phone_and_normalized_name(self):
        self.db.obtener_reservas_activas_por_telefono.return_value = [
            {"id": 7, "nombre": "José-Luis", "codigo_confirmacion": "654321"},
            {"id": 8, "nombre": "María", "codigo_confirmacion": "654322"},
        ]

        result = ejecutar_herramienta_live(
            "consultar_reserva",
            {"telefono": "+34 600 123 456", "nombre": "Jose Luis"},
            self.gestor,
        )

        self.assertTrue(result["exito"])
        self.assertEqual(result["cantidad"], 1)
        self.assertEqual(result["reservas"][0]["id"], 7)
        self.db.obtener_reservas_activas_por_telefono.assert_called_once_with(
            "+34 600 123 456"
        )

    @patch.object(Config, "ALCHIFY_MODE", "complete")
    def test_search_contract_accepts_phone(self):
        declaration = next(
            declaration
            for declaration in obtener_herramientas_live()[0].function_declarations
            if declaration.name == "consultar_reserva"
        )

        self.assertIn("telefono", declaration.parameters_json_schema["properties"])

    @patch.object(Config, "MESSAGE_MODEL", "sms")
    @patch("alchify.messaging.service.enviar_comprobante_reserva_async")
    def test_modify_uses_the_code_returned_by_repository(self, send_receipt):
        self.db.obtener_reserva_por_codigo.return_value = {
            "id": 7,
            "nombre": "Cliente Live",
            "telefono": "600123456",
        }
        self.db.encontrar_combinacion_mesas_disponibles.return_value = [{"id": 1}]
        self.db.modificar_reserva_confirmada.return_value = {
            "ok": True,
            "codigo_confirmacion": "654321",
        }

        result = ejecutar_herramienta_live(
            "modificar_reserva",
            {
                "codigo": "123456",
                "fecha": self._proxima_fecha_abierta(),
                "hora": "14:00",
                "personas": 2,
                "ubicacion": "1",
            },
            self.gestor,
        )

        self.assertTrue(result["exito"])
        self.assertEqual(result["nuevo_codigo"], "654321")
        self.assertEqual(result["comprobante"]["estado"], "programado")
        send_receipt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
