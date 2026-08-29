import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from google.genai import types

from alchify.voice.live.orchestrator import LiveTurnOrchestrator, _normalizar_texto_ubicacion


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gestor = MagicMock()
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor)

    def _datos_cliente(self, zona="Comedor"):
        self.orchestrator.registrar_turno_cliente(
            f"En {zona}, el viernes a las nueve para dos personas"
        )

    async def test_no_invoca_disponibilidad_sin_datos_completos(self):
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("incompleta", "comprobar_disponibilidad", {"fecha": "2026-08-28"})
        self.assertEqual(resultado["estado"], "datos_incompletos")
        ejecutar.assert_not_called()

    async def test_deduplica_disponibilidad(self):
        self._datos_cliente()
        args = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            primera, segunda = await asyncio.gather(
                self.orchestrator.procesar("a", "comprobar_disponibilidad", args),
                self.orchestrator.procesar("b", "comprobar_disponibilidad", args),
            )
        self.assertEqual(primera, segunda)
        ejecutar.assert_called_once()

    async def test_preparar_exige_origen_y_formatea_datos_para_voz(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}
        resultado = await self.orchestrator.procesar("sin-origen", "preparar_reserva", datos)
        self.assertEqual(resultado["estado"], "datos_pendientes_cliente")
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        self.assertEqual(propuesta["datos"]["hora_para_voz"], "las nueve de la noche")
        self.assertEqual(propuesta["datos"]["telefono_para_voz"], "seis, ocho, cuatro — seis, tres, tres — cuatro, cuatro, tres")

    async def test_confirmacion_presentada_es_idempotente(self):
        self._datos_cliente()
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        proposal_id = propuesta["proposal_id"]
        self.assertEqual((await self.orchestrator.procesar("temprano", "confirmar_reserva", {"proposal_id": proposal_id}))["estado"], "propuesta_no_presentada")
        self.orchestrator.registrar_turno_asistente("Resumen completo")
        self.orchestrator.registrar_turno_cliente("Sí, perfecto")
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True, "estado": "confirmada"}) as ejecutar:
            confirmada = await self.orchestrator.procesar("confirmar", "confirmar_reserva", {"proposal_id": proposal_id})
            repetida = await self.orchestrator.procesar("reintento", "confirmar_reserva", {"proposal_id": proposal_id})
        self.assertEqual(confirmada, repetida)
        ejecutar.assert_called_once()

    async def test_correccion_invalida_propuesta(self):
        self._datos_cliente("Terraza")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Terraza", "nombre": "María", "telefono": "684633443"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        self.orchestrator.registrar_turno_asistente("Resumen completo")
        self.orchestrator.registrar_turno_cliente("No, cambia la hora a las diez")
        resultado = await self.orchestrator.procesar("confirmar", "confirmar_reserva", {"proposal_id": propuesta["proposal_id"]})
        self.assertEqual(resultado["estado"], "propuesta_invalidada")

    async def test_abandono_cierra_el_flujo(self):
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            await self.orchestrator.procesar("disp", "comprobar_disponibilidad", {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"})
        resultado = await self.orchestrator.procesar("abandonar", "abandonar_gestion_reserva", {})
        self.assertEqual(resultado["estado"], "gestion_abandonada")
        self.assertFalse(self.orchestrator.flujo_reserva_activo)

    def test_normaliza_zonas(self):
        self.assertEqual(_normalizar_texto_ubicacion("Comedor uno"), "comedor 1")

    def test_respuesta_breve_con_zona_confirma_la_ubicacion(self):
        self.orchestrator.registrar_turno_cliente("Terraza, venga.")

        self.assertEqual(self.orchestrator._ubicacion_confirmada, "2")
        self.assertIn("ubicacion", self.orchestrator._campos_explicitos_cliente)

    def test_en_el_comedor_exterior_confirma_la_zona_correcta(self):
        restaurant = SimpleNamespace(locations=(
            {"id": "1", "nombre": "Comedor Exterior"},
            {"id": "2", "nombre": "Terraza"},
        ))
        with patch("alchify.voice.live.orchestrator.get_restaurant_config", return_value=restaurant):
            self.orchestrator.registrar_turno_cliente("En el Comedor Exterior, por favor.")

        self.assertEqual(self.orchestrator._ubicacion_confirmada, "1")

    async def test_confirmacion_con_propuesta_inventada_indica_repreparar(self):
        self.orchestrator.registrar_turno_cliente("Sí, perfecto")

        resultado = await self.orchestrator.procesar(
            "confirmacion-inventada",
            "confirmar_reserva",
            {"proposal_id": "prop_inventada"},
        )

        self.assertEqual(resultado["estado"], "propuesta_no_encontrada")
        self.assertIn("No vuelvas a pedir confirmación", resultado["siguiente_paso"])

    async def test_function_response_mantiene_correlacion(self):
        llamada = types.FunctionCall(id="id", name="consultar_reserva", args={})
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True}):
            respuesta = await self.orchestrator.procesar_function_call(llamada)
        self.assertEqual(respuesta.id, "id")
        self.assertTrue(respuesta.response["exito"])
