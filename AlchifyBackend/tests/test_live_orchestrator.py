import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from google.genai import types
from alchify.voice.live.orchestrator import LiveTurnOrchestrator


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
        
        resultado = await self.orchestrator.procesar(
            "call-real", 
            "comprobar_disponibilidad", 
            {"fecha": fecha_test.strftime("%Y-%m-%d"), "hora": "14:00", "personas": 2, "ubicacion": "1"}
        )
        self.assertTrue(resultado["disponible"])


if __name__ == "__main__":
    unittest.main()
