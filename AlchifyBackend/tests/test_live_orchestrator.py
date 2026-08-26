import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from google.genai import types
from alchify.voice.live.orchestrator import LiveTurnOrchestrator, _normalizar_texto_ubicacion


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gestor = MagicMock()
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor)

    async def test_deduplica_tool_calls_concurrentes(self):
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"ok": True}) as mock_exec:
            primera, segunda = await asyncio.gather(
                self.orchestrator.procesar("call-1", "comprobar_disponibilidad", {"personas": 2}),
                self.orchestrator.procesar("call-1", "comprobar_disponibilidad", {"personas": 2}),
            )

            self.assertEqual(primera, segunda)
            self.assertEqual(primera, {"ok": True})
            self.assertEqual(mock_exec.call_count, 1)

    async def test_no_consulta_una_ubicacion_que_el_cliente_no_ha_elegido(self):
        """Las alternativas del modelo no equivalen a una elección del cliente."""
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar para cuatro personas dentro, pero aún no sé qué zona elegir."
        )
        args = {"fecha": "2026-08-28", "hora": "22:00", "personas": 4}

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "datos_incompletos"},
        ) as mock_exec:
            await asyncio.gather(
                self.orchestrator.procesar("call-a", "comprobar_disponibilidad", {**args, "ubicacion": "Zona inventada A"}),
                self.orchestrator.procesar("call-b", "comprobar_disponibilidad", {**args, "ubicacion": "Zona inventada B"}),
            )

        # Las dos llamadas se normalizan a ubicación pendiente y comparten
        # resultado: nunca se consulta una sala elegida por el modelo.
        mock_exec.assert_called_once()
        self.assertIsNone(mock_exec.call_args.args[1]["ubicacion"])

    async def test_una_ubicacion_explicita_del_cliente_prevalece_sobre_el_modelo(self):
        self.orchestrator.registrar_turno_cliente("La reserva sería en Comedor.")
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as mock_exec:
            await self.orchestrator.procesar(
                "call-location",
                "comprobar_disponibilidad",
                {"fecha": "2026-08-28", "hora": "22:00", "personas": 4, "ubicacion": "Terraza"},
            )

        self.assertEqual(mock_exec.call_args.args[1]["ubicacion"], "Comedor")

    async def test_no_crea_sin_ubicacion_confirmada_por_cliente(self):
        resultado = await self.orchestrator.procesar(
            "call-create",
            "crear_reserva",
            {"datos_confirmados": True, "ubicacion": "Una zona", "nombre": "Cliente"},
        )
        self.assertFalse(resultado["exito"])
        self.assertIn("explícitamente", resultado["razon"])

    def test_normaliza_numeros_hablados_en_nombres_de_zona(self):
        self.assertEqual(_normalizar_texto_ubicacion("Comedor uno"), "comedor 1")

    async def test_no_crea_una_reserva_si_el_cliente_se_despide(self):
        self.orchestrator.registrar_turno_cliente("La reserva sería en Comedor.")
        self.orchestrator.registrar_turno_cliente("Ciao.")
        resultado = await self.orchestrator.procesar(
            "call-farewell",
            "crear_reserva",
            {"datos_confirmados": True, "ubicacion": "Comedor", "nombre": "Ciao"},
        )
        self.assertFalse(resultado["exito"])
        self.assertIn("despedida", resultado["razon"])

    async def test_acepta_confirmacion_natural_interpretada_por_el_modelo(self):
        self.orchestrator.registrar_turno_cliente("La reserva sería en Comedor.")
        self.orchestrator.registrar_turno_cliente("Perfecto, déjalo así y adelante.")
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"exito": True},
        ) as mock_exec:
            resultado = await self.orchestrator.procesar(
                "call-natural-confirmation",
                "crear_reserva",
                {
                    "fecha": "2026-08-28", "hora": "22:00", "personas": 4,
                    "ubicacion": "Comedor", "nombre": "Cliente",
                    "telefono": "600111222", "datos_confirmados": True,
                },
            )

        self.assertTrue(resultado["exito"])
        mock_exec.assert_called_once()

    async def test_creacion_prematura_pide_el_nombre_en_vez_de_confirmacion_generica(self):
        self.orchestrator.registrar_turno_cliente("En la terraza.")
        resultado = await self.orchestrator.procesar(
            "call-missing-name",
            "crear_reserva",
            {
                "fecha": "2026-08-27", "hora": "16:30", "personas": 6,
                "ubicacion": "Terraza", "telefono": "600111222",
                "datos_confirmados": False,
            },
        )

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["pregunta_cliente"], "¿A nombre de quién quieres hacer la reserva?")
        self.assertNotIn("confirma", resultado["pregunta_cliente"])

    async def test_confirmacion_pendiente_devuelve_los_datos_que_hay_que_recitar(self):
        self.orchestrator.registrar_turno_cliente("En la terraza.")
        resultado = await self.orchestrator.procesar(
            "call-summary-required",
            "crear_reserva",
            {
                "fecha": "2026-08-27", "hora": "16:30", "personas": 6,
                "ubicacion": "Terraza", "nombre": "María",
                "telefono": "600111222", "datos_confirmados": False,
            },
        )

        self.assertEqual(resultado["estado"], "confirmacion_pendiente")
        self.assertEqual(resultado["datos_reserva"]["nombre"], "María")
        self.assertNotIn("mensaje_cliente", resultado)
        self.assertIn("TODOS", resultado["instruccion"])

    async def test_transferencia_exige_pregunta_tecnica_y_confirmacion_posterior(self):
        rechazada = await self.orchestrator.procesar(
            "call-transfer-direct", "transferir_a_camarero", {"confirmado_por_cliente": True}
        )
        self.assertFalse(rechazada["exito"])

        pregunta = await self.orchestrator.procesar(
            "call-transfer-ask", "solicitar_confirmacion_transferencia", {}
        )
        self.assertTrue(pregunta["exito"])
        self.orchestrator.registrar_turno_cliente("Sí, por favor.")

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"exito": True},
        ) as mock_exec:
            aceptada = await self.orchestrator.procesar(
                "call-transfer-confirmed", "transferir_a_camarero", {"confirmado_por_cliente": True}
            )

        self.assertTrue(aceptada["exito"])
        mock_exec.assert_called_once()

    async def test_correlaciona_function_response(self):
        llamada = types.FunctionCall(
            id="call-3",
            name="herramienta_test",
            args={"param": "valor"},
        )

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True}):
            respuesta = await self.orchestrator.procesar_function_call(llamada)

        self.assertEqual(respuesta.id, "call-3")
        self.assertEqual(respuesta.name, "herramienta_test")
        self.assertEqual(respuesta.response["exito"], True)

    async def test_serializa_fechas_de_resultados_para_gemini(self):
        llamada = types.FunctionCall(id="call-fecha", name="consultar_reserva", args={})
        resultado = {
            "exito": True,
            "reservas": [{"inicio": datetime(2026, 8, 20, 13, 0, tzinfo=timezone.utc)}],
        }

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value=resultado):
            respuesta = await self.orchestrator.procesar_function_call(llamada)

        self.assertEqual(respuesta.response["reservas"][0]["inicio"], "2026-08-20T13:00:00+00:00")

    async def test_rechaza_id_vacio(self):
        with self.assertRaises(ValueError):
            await self.orchestrator.procesar("", "comprobar_disponibilidad", {})

    async def test_ejecuta_herramienta_real(self):
        self.gestor.servicio.db = MagicMock()
        self.gestor.servicio.db.encontrar_combinacion_mesas_disponibles.return_value = [1, 2]
        
        # Generar una fecha futura que sea miércoles a domingo (días hábiles)
        from datetime import datetime, timedelta
        fecha_test = datetime.now() + timedelta(days=1)
        while fecha_test.weekday() in (0, 1):
            fecha_test += timedelta(days=1)

        self.orchestrator.registrar_turno_cliente("La reserva sería en Comedor.")
        resultado = await self.orchestrator.procesar(
            "call-real", 
            "comprobar_disponibilidad", 
            {"fecha": fecha_test.strftime("%Y-%m-%d"), "hora": "14:00", "personas": 2, "ubicacion": "1"}
        )
        self.assertTrue(resultado["disponible"])


if __name__ == "__main__":
    unittest.main()
