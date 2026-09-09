import asyncio
import unittest
from unittest.mock import MagicMock, patch

from google.genai import types

from alchify.voice.live.orchestrator import LiveTurnOrchestrator


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gestor = MagicMock()
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor)

    def _datos_cliente(self, zona="Comedor"):
        self.orchestrator.registrar_turno_cliente(
            f"A nombre de María, mi número es 684 633 443, en {zona}, el viernes a las nueve para dos personas"
        )

    async def test_backend_devuelve_faltantes_sin_exigirlos_en_el_schema(self):
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "datos_incompletos", "datos_faltantes": ["hora", "personas", "ubicacion"]},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("incompleta", "comprobar_disponibilidad", {"fecha": "2026-08-28"})
        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["personas"])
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

    async def test_disponibilidad_devuelve_hora_solicitada_para_voz(self):
        self.orchestrator.registrar_turno_cliente("Para dos personas")
        args = {"fecha": "2026-08-28", "hora": "20:30", "personas": 2, "ubicacion": "Comedor"}
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ):
            resultado = await self.orchestrator.procesar(
                "disponibilidad-hora-voz", "comprobar_disponibilidad", args
            )

        self.assertEqual(resultado["hora_para_voz"], "las ocho y media de la noche")

    async def test_alternativas_de_disponibilidad_se_formatean_para_voz(self):
        self.orchestrator.registrar_turno_cliente("Somos dos")
        args = {"fecha": "2026-08-28", "hora": "20:30", "personas": 2, "ubicacion": "Comedor"}
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={
                "estado": "sin_disponibilidad",
                "disponible": False,
                "alternativas": ["20:00", "21:00"],
            },
        ):
            resultado = await self.orchestrator.procesar(
                "alternativas-hora-voz", "comprobar_disponibilidad", args
            )

        self.assertEqual(resultado["hora_para_voz"], "las ocho y media de la noche")
        self.assertEqual(
            resultado["alternativas_para_voz"],
            ["las ocho de la noche", "las nueve de la noche"],
        )

    async def test_consulta_anota_horas_de_reservas_anidadas(self):
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={
                "exito": True,
                "reservas": [
                    {"codigo": "ABC123", "hora": "20:30"},
                    {"codigo": "DEF456", "hora_local": "21:15"},
                ],
            },
        ):
            resultado = await self.orchestrator.procesar(
                "consulta-horas-voz", "consultar_reserva", {"nombre": "María"}
            )

        self.assertEqual(
            resultado["reservas"][0]["hora_para_voz"],
            "las ocho y media de la noche",
        )
        self.assertEqual(
            resultado["reservas"][1]["hora_para_voz"],
            "las nueve y cuarto de la noche",
        )

    async def test_preparar_acepta_datos_estructurados_y_formatea_para_voz(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("sin-origen", "preparar_reserva", datos)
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
            repetida = await self.orchestrator.procesar("reintento", "confirmar_reserva", {})
        self.assertEqual(confirmada, repetida)
        ejecutar.assert_called_once()

    async def test_nueva_preparacion_reemplaza_propuesta_corregida(self):
        self._datos_cliente("Terraza")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Terraza", "nombre": "María", "telefono": "684633443"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        self.orchestrator.registrar_turno_cliente("No, cambia la hora a las diez")
        datos_corregidos = {**datos, "hora": "22:00"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            nueva = await self.orchestrator.procesar("repreparar", "preparar_reserva", datos_corregidos)
        self.assertEqual(nueva["datos"]["hora"], "22:00")
        self.assertEqual(self.orchestrator._propuestas[propuesta["proposal_id"]]["estado"], "reemplazada")

    async def test_abandono_cierra_el_flujo(self):
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            await self.orchestrator.procesar("disp", "comprobar_disponibilidad", {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"})
        resultado = await self.orchestrator.procesar("abandonar", "abandonar_gestion_reserva", {})
        self.assertEqual(resultado["estado"], "gestion_abandonada")
        self.assertFalse(self.orchestrator.flujo_reserva_activo)

    async def test_confirmacion_con_propuesta_inventada_recupera_la_pendiente(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        self.orchestrator.registrar_turno_asistente("Resumen completo de la reserva")
        self.orchestrator.registrar_turno_cliente("Sí, perfecto")

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True, "estado": "confirmada"}) as ejecutar:
            resultado = await self.orchestrator.procesar(
                "confirmacion-inventada",
                "confirmar_reserva",
                {"proposal_id": "prop_inventada"},
            )

        self.assertEqual(resultado["estado"], "confirmada")
        ejecutar.assert_called_once()

    async def test_confirmacion_sin_id_usa_la_ultima_propuesta(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}
        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            await self.orchestrator.procesar("preparar", "preparar_reserva", datos)
        self.orchestrator.registrar_turno_asistente("Resumen completo de la reserva")
        self.orchestrator.registrar_turno_cliente("Correcto")

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True, "estado": "confirmada"}):
            resultado = await self.orchestrator.procesar("confirmar-sin-id", "confirmar_reserva", {})

        self.assertEqual(resultado["estado"], "confirmada")

    async def test_sin_propuesta_real_sigue_sin_confirmar(self):
        self.orchestrator.registrar_turno_cliente("Sí, perfecto")

        resultado = await self.orchestrator.procesar(
            "sin-propuesta",
            "confirmar_reserva",
            {"proposal_id": "prop_inventada"},
        )

        self.assertEqual(resultado["estado"], "propuesta_no_encontrada")

    async def test_preparar_rechaza_marcador_generico_del_modelo(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "Cliente", "telefono": "684633443"}

        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("nombre-generico", "preparar_reserva", datos)

        self.assertEqual(resultado, {"estado": "datos_incompletos", "datos_faltantes": ["nombre"]})
        ejecutar.assert_not_called()

    async def test_preparar_confia_en_nombre_estructurado_por_la_ia(self):
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "Pablo", "telefono": "684633443"}

        self._datos_cliente()
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("nombre-inventado", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertEqual(resultado["datos"]["nombre"], "Pablo")

    async def test_una_variacion_ortografica_no_bloquea_la_reserva(self):
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor, telefono_llamante="684633443")
        self.orchestrator.registrar_turno_cliente(
            "Para hoy a las diez y media, seis personas en la terraza, a nombre de Eloy"
        )
        datos = {"fecha": "2026-08-29", "hora": "22:30", "personas": 6,
                 "ubicacion": "Terraza", "nombre": "Eloi", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("nombre-asr", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertEqual(resultado["datos"]["nombre"], "Eloi")

    async def test_preparar_sigue_rechazando_nombre_si_cliente_no_dijo_ninguno(self):
        self.orchestrator.registrar_turno_cliente(
            "Para hoy a las diez y media, seis personas en la terraza"
        )
        datos = {"fecha": "2026-08-29", "hora": "22:30", "personas": 6,
                 "ubicacion": "Terraza", "nombre": "Cliente", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("nombre-ausente", "preparar_reserva", datos)

        self.assertEqual(resultado, {"estado": "datos_incompletos", "datos_faltantes": ["nombre"]})
        ejecutar.assert_not_called()

    async def test_nombre_breve_es_valido_despues_de_preguntarlo(self):
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor, telefono_llamante="684633443")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "Pablo", "telefono": "684633443"}
        self.orchestrator.registrar_turno_cliente("Para el viernes a las nueve, dos personas en comedor")
        self.orchestrator.registrar_turno_asistente("¿A nombre de quién?")
        self.orchestrator.registrar_turno_cliente("Pablo")

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("nombre-real", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")

    async def test_telefono_del_llamante_sustituye_el_valor_del_modelo(self):
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor, telefono_llamante="+34 684 633 443")
        self._datos_cliente()
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "600000000"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-sistema", "preparar_reserva", datos)

        self.assertEqual(resultado["datos"]["telefono"], "684633443")

    async def test_preparar_acepta_telefono_interpretado_si_no_hay_caller_id(self):
        self.orchestrator.registrar_turno_cliente("A nombre de María, el viernes a las nueve para dos personas en comedor")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-inventado", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertEqual(resultado["datos"]["telefono"], "684633443")

    async def test_disponibilidad_rechaza_comensales_inventados_por_la_ia(self):
        self.orchestrator.registrar_turno_cliente("Para hoy a las tres y media")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 1, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("disponibilidad-inventada", "comprobar_disponibilidad", argumentos)

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["personas"])
        ejecutar.assert_not_called()

    async def test_disponibilidad_rechaza_un_comensal_si_cliente_dijo_dos(self):
        self.orchestrator.registrar_turno_cliente("Somos dos, para hoy a las tres y media")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 1, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("disponibilidad-uno-por-defecto", "comprobar_disponibilidad", argumentos)

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["personas"])
        ejecutar.assert_not_called()

    async def test_respuesta_breve_a_pregunta_de_comensales_habilita_disponibilidad(self):
        self.orchestrator.registrar_turno_asistente("¿Para cuántas personas sería?")
        self.orchestrator.registrar_turno_cliente("Dos")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 2, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            resultado = await self.orchestrator.procesar("disponibilidad-dos", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_preparar_reserva_tampoco_admite_comensales_sin_origen(self):
        self.orchestrator.registrar_turno_cliente("A nombre de María, el viernes a las nueve en comedor")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 1,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("preparar-sin-personas", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["personas"])
        ejecutar.assert_not_called()

    async def test_confirmacion_de_datos_por_cliente_habilita_disponibilidad(self):
        self.orchestrator.registrar_turno_asistente(
            "Para hoy a las tres y media, dos personas en la terraza, ¿sería correcto?"
        )
        self.orchestrator.registrar_turno_cliente("Sí, correcto")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 2, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            resultado = await self.orchestrator.procesar("disponibilidad-confirmada", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_pregunta_seria_y_respuesta_si_confirman_los_datos_recapitulados(self):
        self.orchestrator.registrar_turno_asistente(
            "¿Sería entonces para hoy a las seis, doce personas en la terraza?"
        )
        self.orchestrator.registrar_turno_cliente("Sí")
        argumentos = {"fecha": "2026-08-29", "hora": "18:00", "personas": 12, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            resultado = await self.orchestrator.procesar("recapitulacion", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_hora_relativa_cuenta_como_dato_aportado(self):
        self.orchestrator.registrar_turno_cliente(
            "Para dentro de 1/2 hora en la terraza para 12 personas"
        )
        argumentos = {"fecha": "2026-08-29", "hora": "18:05", "personas": 12, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            resultado = await self.orchestrator.procesar("hora-relativa", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_todo_bien_amigo_confirma_una_propuesta(self):
        self._datos_cliente("Terraza")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Terraza", "nombre": "María", "telefono": "684633443"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            propuesta = await self.orchestrator.procesar("preparar-natural", "preparar_reserva", datos)
        self.orchestrator.registrar_turno_asistente("¿Está todo bien?")
        self.orchestrator.registrar_turno_cliente("Todo bien, amigo.")

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True, "estado": "confirmada"}) as ejecutar:
            resultado = await self.orchestrator.procesar(
                "confirmar-natural", "confirmar_reserva", {"proposal_id": propuesta["proposal_id"]}
            )

        self.assertEqual(resultado["estado"], "confirmada")
        ejecutar.assert_called_once()

    async def test_function_response_mantiene_correlacion(self):
        llamada = types.FunctionCall(id="id", name="consultar_reserva", args={})
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True}):
            respuesta = await self.orchestrator.procesar_function_call(llamada)
        self.assertEqual(respuesta.id, "id")
        self.assertTrue(respuesta.response["exito"])
