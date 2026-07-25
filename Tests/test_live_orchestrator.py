import asyncio
import unittest
from unittest.mock import MagicMock, patch

from google.genai import types
from NucleoAlchi.voice.live.orchestrator import LiveTurnOrchestrator


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gestor = MagicMock()
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor)

    async def test_deduplica_tool_calls_concurrentes(self):
        with patch("NucleoAlchi.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"ok": True}) as mock_exec:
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

        with patch("NucleoAlchi.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True}):
            respuesta = await self.orchestrator.procesar_function_call(llamada)

        self.assertEqual(respuesta.id, "call-3")
        self.assertEqual(respuesta.name, "herramienta_test")
        self.assertEqual(respuesta.response["exito"], True)

    async def test_rechaza_id_vacio(self):
        with self.assertRaises(ValueError):
            await self.orchestrator.procesar("", "comprobar_disponibilidad", {})

    async def test_ejecuta_herramienta_real(self):
        self.gestor.servicio.db = MagicMock()
        self.gestor.servicio.db.encontrar_combinacion_mesas_disponibles.return_value = [1, 2]
        
        # Sábado 2026-07-25 es un día hábil (no es lunes ni martes) a las 14:00 (hora de comida)
        resultado = await self.orchestrator.procesar(
            "call-real", 
            "comprobar_disponibilidad", 
            {"fecha": "2026-07-25", "hora": "14:00", "personas": 2}
        )
        self.assertTrue(resultado["disponible"])


if __name__ == "__main__":
    unittest.main()