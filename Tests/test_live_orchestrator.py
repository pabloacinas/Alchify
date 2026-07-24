import asyncio
import time
import unittest

from google.genai import types

from NucleoAlchi.voice.live.orchestrator import LiveTurnOrchestrator


class GestorFake:
    def __init__(self):
        self.estado = "INACTIVO"
        self.ultima_accion = None

    def hay_flujo_reserva_activo(self):
        return self.estado != "INACTIVO"


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gestor = GestorFake()
        self.llamadas = []

        def procesador(mensaje, *args, **kwargs):
            self.llamadas.append(mensaje)
            time.sleep(0.02)
            yield "Respuesta: "
            yield mensaje

        self.orchestrator = LiveTurnOrchestrator(
            cliente_texto=None,
            carta_md="carta",
            horario_md="horario",
            gestor=self.gestor,
            historial=[],
            procesador_turno=procesador,
        )

    async def test_deduplica_tool_calls_concurrentes(self):
        primera, segunda = await asyncio.gather(
            self.orchestrator.procesar("call-1", "quiero reservar"),
            self.orchestrator.procesar("call-1", "quiero reservar"),
        )

        self.assertEqual(primera, segunda)
        self.assertEqual(self.llamadas, ["quiero reservar"])

    async def test_devuelve_estado_del_nucleo(self):
        self.gestor.estado = "PIDIENDO_FECHA"
        self.gestor.ultima_accion = "PEDIR_FECHA"

        resultado = await self.orchestrator.procesar("call-2", "reserva")

        self.assertEqual(resultado["texto"], "Respuesta: reserva")
        self.assertEqual(resultado["estado"], "PIDIENDO_FECHA")
        self.assertEqual(resultado["accion"], "PEDIR_FECHA")
        self.assertTrue(resultado["flujo_reserva_activo"])
        self.assertFalse(resultado["finalizado"])

    async def test_correlaciona_function_response(self):
        llamada = types.FunctionCall(
            id="call-3",
            name="procesar_turno_alchi",
            args={"mensaje": "hola"},
        )

        respuesta = await self.orchestrator.procesar_function_call(llamada)

        self.assertEqual(respuesta.id, "call-3")
        self.assertEqual(respuesta.name, "procesar_turno_alchi")
        self.assertEqual(respuesta.response["texto"], "Respuesta: hola")

    async def test_rechaza_mensaje_vacio(self):
        with self.assertRaises(ValueError):
            await self.orchestrator.procesar("call-4", " ")

    async def test_mensaje_interno_no_ejecuta_nucleo(self):
        orchestrator = LiveTurnOrchestrator(
            cliente_texto=None,
            carta_md="carta",
            horario_md="horario",
            gestor=self.gestor,
            historial=[],
            procesador_turno=lambda *args, **kwargs: self.fail("No debe ejecutarse"),
            mensajes_internos={"[INICIAR_LLAMADA]": "Hola desde Live."},
        )

        resultado = await orchestrator.procesar("call-saludo", "[INICIAR_LLAMADA]")

        self.assertEqual(resultado["texto"], "Hola desde Live.")
        self.assertEqual(resultado["accion"], "SALUDO_INICIAL")
        self.assertFalse(resultado["flujo_reserva_activo"])


if __name__ == "__main__":
    unittest.main()