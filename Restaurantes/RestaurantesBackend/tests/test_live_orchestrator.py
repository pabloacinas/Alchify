import asyncio
import unittest
import pytest
from unittest.mock import MagicMock, patch

from google.genai import types

from alchify.voice.live.orchestrator import LiveTurnOrchestrator


@pytest.fixture(autouse=True)
def politica_local_del_orquestador(monkeypatch):
    # Esta suite usa repositorios dobles; sus políticas tampoco deben leer PostgreSQL.
    from alchify.restaurant.automation import effective_policy
    monkeypatch.setattr('alchify.restaurant.automation.automation_policy', lambda: effective_policy())


class TestLiveTurnOrchestrator(unittest.IsolatedAsyncioTestCase):
    async def test_transferencia_aceptada_sin_tool_previa_y_reintento_idempotente(self):
        from alchify.config import Config

        self.orchestrator.registrar_turno_cliente("Me he dejado el bolso ayer por la noche")
        self.orchestrator.registrar_turno_asistente("¿Quieres que te pase con el restaurante?")
        self.orchestrator.registrar_turno_cliente("Sí")
        with patch.object(Config, "TRANSFER_ENABLED", True):
            resultado = await self.orchestrator.procesar(
                "transfer", "transferir_a_camarero", {"confirmado_por_cliente": True},
            )
            repetido = await self.orchestrator.procesar(
                "transfer", "transferir_a_camarero", {"confirmado_por_cliente": True},
            )
        self.assertEqual(resultado, {"exito": True, "estado": "transferencia_autorizada"})
        self.assertEqual(repetido, resultado)

    def setUp(self):
        self.gestor = MagicMock()
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor)

    def _datos_cliente(self, zona="Comedor"):
        self.orchestrator.registrar_turno_cliente(
            f"A nombre de María, mi número es 684 633 443, en {zona}, el viernes a las nueve para dos personas"
        )


    async def test_hora_actual_permitida_ante_pregunta_temporal_explicita(self):
        self.orchestrator.registrar_turno_cliente("¿Qué hora es ahora?")

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"fecha": "2026-09-25", "hora": "01:15"},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar(
                "hora-explicita", "consultar_hora_actual", {}
            )

        self.assertEqual(resultado["hora"], "01:15")
        ejecutar.assert_called_once_with("consultar_hora_actual", {}, self.gestor)

    async def test_hora_actual_permitida_para_manana_durante_reserva(self):
        self.orchestrator.registrar_turno_cliente("Quiero hacer una reserva")
        self.orchestrator._flujo_reserva_activo = True
        self.orchestrator.registrar_turno_cliente("Para mañana a las dos")

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"fecha": "2026-09-25", "hora": "01:15"},
        ) as ejecutar:
            await self.orchestrator.procesar(
                "hora-reserva-relativa", "consultar_hora_actual", {}
            )

        ejecutar.assert_called_once_with("consultar_hora_actual", {}, self.gestor)

    async def test_backend_devuelve_faltantes_sin_exigirlos_en_el_schema(self):
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "datos_incompletos", "datos_faltantes": ["hora", "personas", "ubicacion"]},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("incompleta", "comprobar_disponibilidad", {"fecha": "2026-08-28"})
        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["hora", "personas", "ubicacion"])
        ejecutar.assert_called_once()

    async def test_dia_cerrado_se_rechaza_antes_de_pedir_datos_faltantes(self):
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar hoy a las 14:30 o a las 15:00"
        )

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar(
                "martes-cerrado",
                "comprobar_disponibilidad",
                {"fecha": "2026-09-22", "hora": "15:00"},
            )

        self.assertEqual(resultado["estado"], "fecha_invalida")
        self.assertEqual(resultado["razon"], "El local está cerrado ese día.")
        ejecutar.assert_not_called()

    async def test_resuelve_hora_con_candidata_estructurada_sin_patrones_de_frase(self):
        self.orchestrator.registrar_turno_cliente(
            "Para dos personas en comedor a las 14:30 o a las 15:00"
        )
        base = {
            "fecha": "2030-09-25",
            "personas": 2,
            "ubicacion": "Comedor",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
            await self.orchestrator.procesar(
                "candidata-uno", "comprobar_disponibilidad", {**base, "hora": "14:30"}
            )
            await self.orchestrator.procesar(
                "candidata-dos", "comprobar_disponibilidad", {**base, "hora": "15:00"}
            )
            self.orchestrator.registrar_turno_cliente("Me quedo con la segunda opción.")
            resultado = await self.orchestrator.procesar(
                "candidata-elegida", "comprobar_disponibilidad", {**base, "hora": "15:00"}
            )

        self.assertTrue(resultado["disponible"])
        self.assertEqual(ejecutar.call_count, 3)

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

    async def test_permite_consultas_distintas_decididas_por_modelo_en_un_turno(self):
        self._datos_cliente()
        primera = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"}
        segunda = {**primera, "hora": "21:30"}
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            await self.orchestrator.procesar("primera-hora", "comprobar_disponibilidad", primera)
            resultado = await self.orchestrator.procesar("segunda-hora", "comprobar_disponibilidad", segunda)
        self.assertTrue(resultado["disponible"])
        self.assertEqual(ejecutar.call_count, 2)


    async def test_respuesta_pues_para_seis_conserva_comensales_para_disponibilidad(self):
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar mañana a las nueve y media en el comedor"
        )
        self.orchestrator.registrar_turno_asistente("¿Para cuántas personas sería?")
        self.orchestrator.registrar_turno_cliente("Pues para seis.")

        argumentos = {
            "fecha": "2026-08-28",
            "hora": "21:30",
            "personas": 6,
            "ubicacion": "Comedor",
        }
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar(
                "pues-para-seis", "comprobar_disponibilidad", argumentos
            )

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_hora_interpretada_por_modelo_no_se_reescribe_por_transcripcion(self):
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar mañana a las 9 para dos personas en terraza"
        )
        self.orchestrator.registrar_turno_asistente("¿A las nueve de la mañana o de la noche?")
        self.orchestrator.registrar_turno_cliente("De la noche")
        argumentos = {"fecha": "2026-08-28", "hora": "09:00", "personas": 2, "ubicacion": "Terraza"}
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            await self.orchestrator.procesar("nueve-noche", "comprobar_disponibilidad", argumentos)
        self.assertEqual(ejecutar.call_args.args[1]["hora"], "09:00")

    def test_retencion_de_audio_depende_de_la_gestion_y_no_de_palabras_clave(self):
        self.orchestrator.registrar_turno_cliente("Quiero reservar una mesa para mañana")
        self.assertFalse(self.orchestrator.debe_retener_audio_proximo_turno())
        self.orchestrator._flujo_reserva_activo = True
        self.assertTrue(self.orchestrator.debe_retener_audio_proximo_turno())

    async def test_disponibilidad_devuelve_hora_solicitada_para_voz(self):
        self._datos_cliente()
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
        self._datos_cliente()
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

    async def test_disponibilidad_durante_modificacion_conserva_datos_y_operacion(self):
        db = MagicMock()
        db.db = db
        self.gestor.servicio = db
        db.obtener_reserva_por_codigo.return_value = {
            "id": 181,
            "fecha": "2030-09-25",
            "hora": "21:30",
            "personas": 6,
            "ubicacion_id": "1",
            "nombre": "Nacho",
            "telefono": "629048502",
            "actualizado_en": "2026-09-21T23:58:13.967867+02:00",
        }
        db.consultar_disponibilidad_reservas.return_value = {"available": True}

        self.orchestrator.registrar_turno_cliente(
            "Sí, mira, vamos a ser 10 personas. ¿Y la hora se podría cambiar?"
        )
        inicial = await self.orchestrator.procesar(
            "modificar-personas",
            "preparar_modificacion",
            {"codigo": "145072", "personas": 10},
        )
        self.assertEqual(inicial["operacion"], "modificacion")

        self.orchestrator.registrar_turno_asistente(
            "De acuerdo. ¿Qué nueva hora tenías pensada?"
        )
        self.orchestrator.registrar_turno_cliente("Pues a las once.")
        continuada = await self.orchestrator.procesar(
            "modificar-hora",
            "comprobar_disponibilidad",
            {
                "fecha": "2030-09-25",
                "hora": "23:00",
                "personas": 10,
                "ubicacion": "Comedor",
                "dia_semana_indicado": "miércoles",
            },
        )

        self.assertEqual(continuada["operacion"], "modificacion")
        self.assertEqual(continuada["datos"]["personas"], 10)
        self.assertEqual(continuada["datos"]["hora"], "23:00")
        self.assertEqual(continuada["datos"]["ubicacion"], "Comedor")
        db.consultar_disponibilidad_reservas.assert_called_with(
            "2030-09-25",
            "23:00",
            10,
            exclude_reserva_id=181,
            ubicacion_id="1",
            origen="voz",
        )

    async def test_preparar_reserva_no_degrada_modificacion_activa_a_reserva_nueva(self):
        db = MagicMock()
        db.db = db
        self.gestor.servicio = db
        db.obtener_reserva_por_codigo.return_value = {
            "id": 181,
            "fecha": "2030-09-25",
            "hora": "21:30",
            "personas": 6,
            "ubicacion_id": "1",
            "nombre": "Nacho",
            "telefono": "629048502",
            "actualizado_en": "2026-09-21T23:58:13.967867+02:00",
        }
        db.consultar_disponibilidad_reservas.return_value = {"available": True}

        self.orchestrator.registrar_turno_cliente("Vamos a ser 10 personas.")
        await self.orchestrator.procesar(
            "modificacion-inicial",
            "preparar_modificacion",
            {"codigo": "145072", "personas": 10},
        )
        self.orchestrator.registrar_turno_cliente("A las once en la terraza.")

        resultado = await self.orchestrator.procesar(
            "modelo-se-equivoca-de-tool",
            "preparar_reserva",
            {
                "fecha": "2030-09-25",
                "hora": "23:00",
                "personas": 10,
                "ubicacion": "Terraza",
                "nombre": "Nacho",
                "telefono": "629048502",
            },
        )

        self.assertEqual(resultado["operacion"], "modificacion")
        self.assertEqual(resultado["datos"]["hora"], "23:00")
        self.assertEqual(resultado["datos"]["personas"], 10)
        self.assertEqual(resultado["datos"]["ubicacion"], "Terraza")
        pendiente = self.orchestrator._propuestas[self.orchestrator._propuesta_pendiente_id]
        self.assertEqual(pendiente["operacion"], "modificacion")
        self.assertEqual(pendiente["reserva_id"], 181)

        self.orchestrator.registrar_turno_asistente(
            "Entonces quedaría para 10 personas a las once en la terraza. ¿Es correcto?"
        )
        self.orchestrator.registrar_turno_cliente("Sí.")
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"exito": True, "estado": "confirmada"},
        ) as ejecutar:
            confirmada = await self.orchestrator.procesar(
                "confirmar-modificacion-protegida",
                "confirmar_modificacion",
                {},
            )

        self.assertTrue(confirmada["exito"])
        self.assertEqual(ejecutar.call_args.args[0], "modificar_reserva")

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

    async def test_telefono_alternativo_del_modelo_no_exige_coincidencia_literal(self):
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor, telefono_llamante="+34 684 633 443")
        self._datos_cliente()
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "600000000"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-sistema", "preparar_reserva", datos)

        self.assertEqual(resultado["datos"]["telefono_origen"], "cliente")
        self.assertEqual(self.orchestrator._obtener_propuesta_pendiente()["datos"]["telefono"], "600000000")

    def test_telefono_llamante_tardio_actualiza_contexto_precalentado(self):
        self.orchestrator.actualizar_telefono_llamante("+34 684 633 443")
        self.assertEqual(self.orchestrator._telefono_llamante, "684633443")
        self.assertEqual(self.orchestrator._telefono_contacto, "684633443")
        self.assertEqual(self.orchestrator._telefono_origen, "llamante")

    async def test_preparar_usa_caller_id_cuando_modelo_omite_telefono(self):
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor, telefono_llamante="+34 684 633 443"
        )
        self._datos_cliente()
        datos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2,
            "ubicacion": "Comedor", "nombre": "María",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ):
            resultado = await self.orchestrator.procesar(
                "telefono-llamante-omitido", "preparar_reserva", datos
            )

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertEqual(resultado["datos"]["telefono_origen"], "llamante")
        self.assertEqual(
            self.orchestrator._obtener_propuesta_pendiente()["datos"]["telefono"],
            "684633443",
        )

    async def test_frase_sobre_numero_llamante_no_desplaza_caller_id(self):
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor, telefono_llamante="+34 684 633 443"
        )
        self._datos_cliente()
        datos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2,
            "ubicacion": "Comedor", "nombre": "María",
            "telefono": "el número desde el que llama",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ):
            resultado = await self.orchestrator.procesar(
                "telefono-llamante-descrito", "preparar_reserva", datos
            )

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertEqual(resultado["datos"]["telefono_origen"], "llamante")
        self.assertEqual(
            self.orchestrator._obtener_propuesta_pendiente()["datos"]["telefono"],
            "684633443",
        )

    async def test_preparar_acepta_telefono_interpretado_si_no_hay_caller_id(self):
        self.orchestrator.registrar_turno_cliente("A nombre de María, el viernes a las nueve para dos personas en comedor")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-inventado", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertNotIn("telefono", resultado["datos"])
        self.assertEqual(resultado["datos"]["telefono_origen"], "cliente")

    async def test_consulta_vacia_reutiliza_telefono_llamante(self):
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor, telefono_llamante="+34 684 633 443"
        )
        self.orchestrator.registrar_turno_cliente(
            "Quiero consultar la reserva que hice desde este número"
        )

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"exito": True, "reservas": []},
        ) as ejecutar:
            await self.orchestrator.procesar(
                "consulta-caller-id", "consultar_reserva", {"telefono": ""}
            )

        ejecutar.assert_called_once_with(
            "consultar_reserva", {"telefono": "684633443"}, self.gestor
        )


    async def test_grupo_grande_se_bloquea_antes_de_consultar_mesas(self):
        self.orchestrator.registrar_turno_cliente(
            "Somos 20 personas el viernes a las nueve en terraza"
        )
        argumentos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 20, "ubicacion": "Terraza"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("grupo-grande", "comprobar_disponibilidad", argumentos)
        self.assertEqual(resultado["estado"], "grupo_supera_limite")
        self.assertFalse(resultado["consulta_realizada"])
        ejecutar.assert_not_called()

    async def test_respuesta_breve_a_pregunta_de_comensales_habilita_disponibilidad(self):
        self.orchestrator.registrar_turno_cliente("Para el viernes a las tres y media en terraza")
        self.orchestrator.registrar_turno_asistente("¿Para cuántas personas sería?")
        self.orchestrator.registrar_turno_cliente("Dos")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 2, "ubicacion": "Terraza"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as ejecutar:
            resultado = await self.orchestrator.procesar("disponibilidad-dos", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()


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

    async def _propuesta_lista_para_confirmar(self, *, orchestrator=None):
        orchestrator = orchestrator or self.orchestrator
        orchestrator.registrar_turno_cliente(
            "El viernes a las nueve, para dos personas en comedor, a nombre de María"
        )
        datos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2,
            "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443",
        }
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ):
            propuesta = await orchestrator.procesar("preparar-base", "preparar_reserva", datos)
        orchestrator.registrar_turno_asistente(
            "Reserva para dos personas el viernes a las nueve en comedor, a nombre de María. ¿Es correcto?"
        )
        return propuesta, datos

    async def test_confirmacion_natural_no_depende_de_una_formula_literal(self):
        propuesta, _ = await self._propuesta_lista_para_confirmar()
        self.orchestrator.registrar_turno_cliente("Me parece perfecto, hagámoslo así")

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"exito": True, "estado": "confirmada"},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar(
                "confirmacion-natural", "confirmar_reserva", {"proposal_id": propuesta["proposal_id"]}
            )

        self.assertEqual(resultado["estado"], "confirmada")
        ejecutar.assert_called_once()

    async def test_no_confirma_en_el_mismo_turno_en_que_se_presenta(self):
        propuesta, _ = await self._propuesta_lista_para_confirmar()

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar(
                "sin-turno-posterior", "confirmar_reserva", {"proposal_id": propuesta["proposal_id"]}
            )

        self.assertEqual(resultado["estado"], "propuesta_no_presentada")
        ejecutar.assert_not_called()


    async def test_una_zona_posterior_resuelve_la_ambiguedad(self):
        self.orchestrator.registrar_turno_cliente(
            "El viernes a las nueve para dos personas, comedor o terraza"
        )
        self.orchestrator.registrar_turno_asistente("¿Qué zona prefieres?")
        self.orchestrator.registrar_turno_cliente("Terraza")
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Terraza",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("zona-resuelta", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()


    async def test_una_hora_posterior_resuelve_la_ambiguedad(self):
        self.orchestrator.registrar_turno_cliente(
            "Para dos personas en comedor a las 20:30 o a las 21:00"
        )
        self.orchestrator.registrar_turno_asistente("¿Cuál de las dos horas prefieres?")
        self.orchestrator.registrar_turno_cliente("A las 21:00")
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("hora-resuelta", "comprobar_disponibilidad", argumentos)

        self.assertTrue(resultado["disponible"])
        ejecutar.assert_called_once()

    async def test_consultas_distintas_no_reutilizan_resultado_de_disponibilidad(self):
        self._datos_cliente()
        combinaciones = (
            {"fecha": "2026-08-28", "hora": "20:30", "personas": 2, "ubicacion": "Comedor"},
            {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"},
        )
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
            resultados = [
                await self.orchestrator.procesar(f"fanout-{indice}", "comprobar_disponibilidad", args)
                for indice, args in enumerate(combinaciones)
            ]

        self.assertEqual(ejecutar.call_count, 2)
        self.assertEqual(resultados[0]["hora_para_voz"], "las ocho y media de la noche")
        self.assertTrue(resultados[1]["disponible"])
        self.assertNotEqual(
            self.orchestrator._clave_semantica("comprobar_disponibilidad", combinaciones[0]),
            self.orchestrator._clave_semantica(
                "comprobar_disponibilidad",
                {**combinaciones[0], "ubicacion": "Terraza"},
            ),
        )

    async def test_un_nuevo_turno_permite_otra_comprobacion(self):
        self._datos_cliente()
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
        }
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            await self.orchestrator.procesar("turno-uno", "comprobar_disponibilidad", argumentos)
            self.orchestrator.registrar_turno_cliente("Sí, comprueba de nuevo a las nueve en comedor")
            await self.orchestrator.procesar("turno-dos", "comprobar_disponibilidad", argumentos)

        self.assertEqual(ejecutar.call_count, 2)


    async def test_grupo_compuesto_no_se_reduce_al_primer_numero_de_la_frase(self):
        self.orchestrator.registrar_turno_cliente("El jueves a las tres de la tarde.")
        self.orchestrator.registrar_turno_asistente("¿Para cuántas personas sería?")
        self.orchestrator.registrar_turno_cliente(
            "Vamos a ser tres adultos, tres bebés con carrito y también viene una persona con silla de ruedas."
        )
        notes = "Tres bebés con carrito; una persona en silla de ruedas"
        await self.orchestrator.procesar("notas", "guardar_observaciones", {"observaciones": notes})
        args = {"fecha": "2030-09-26", "hora": "15:00", "personas": 4, "ubicacion": "Comedor"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as execute:
            result = await self.orchestrator.procesar("grupo-compuesto", "comprobar_disponibilidad", args)
            proposal = await self.orchestrator.procesar("propuesta-compuesta", "preparar_reserva", {
                **args, "nombre": "Ana", "telefono": "600123456",
            })
        self.assertTrue(result["disponible"])
        self.assertEqual(execute.call_args_list[0].args[1], args)
        self.assertEqual(proposal["datos"]["personas"], 4)
        self.assertEqual(proposal["datos"]["observaciones"], notes)
        self.assertEqual(proposal["datos"]["hora_para_voz"], "las tres de la tarde")
        self.orchestrator.registrar_turno_asistente("Resumen con observaciones. ¿Es correcto?")
        self.orchestrator.registrar_turno_cliente("Perfecto, adelante.")
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"exito": True}) as execute:
            await self.orchestrator.procesar("confirmar-compuesta", "confirmar_reserva", {})
        self.assertEqual(execute.call_args.args[1]["personas"], 4)
        self.assertEqual(execute.call_args.args[1]["observaciones"], notes)

    async def test_negacion_y_correccion_no_bloquean_los_datos_del_modelo(self):
        self.orchestrator.registrar_turno_cliente(
            "Éramos ocho, pero tres no vienen: al final cinco. En el comedor, no en terraza; a las tres, no a las dos."
        )
        args = {"fecha": "2030-09-26", "hora": "15:00", "personas": 5, "ubicacion": "Comedor"}
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}) as execute:
            result = await self.orchestrator.procesar("correccion-completa", "comprobar_disponibilidad", args)
        self.assertTrue(result["disponible"])
        execute.assert_called_once_with("comprobar_disponibilidad", args, self.gestor)

    async def test_consulta_temporal_no_depende_de_una_frase_literal(self):
        self.orchestrator.registrar_turno_cliente("Quería ir el jueves que viene.")
        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"fecha": "2030-09-25"}) as execute:
            result = await self.orchestrator.procesar("fecha-relative", "consultar_hora_actual", {})
        self.assertEqual(result["fecha"], "2030-09-25")
        execute.assert_called_once_with("consultar_hora_actual", {}, self.gestor)


def test_voice_reservation_requires_server_call_identity():
    orchestrator = LiveTurnOrchestrator(object())
    orchestrator.twilio_booking = True
    for tool in ("preparar_reserva", "confirmar_reserva"):
        result = orchestrator._procesar_sincrono(tool, {"call_sid": "CA" + "1" * 32})
        assert result["estado"] == "identidad_llamada_no_disponible"
    assert orchestrator._procesar_sincrono("crear_reserva", {})["estado"] == "operacion_no_permitida"
