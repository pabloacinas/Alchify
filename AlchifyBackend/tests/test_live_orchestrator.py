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

    async def test_hora_actual_rechazada_si_el_cliente_pregunta_por_el_restaurante(self):
        self.orchestrator.registrar_turno_cliente(
            "¿Me puedes contar un poco de qué va el restaurante?"
        )

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar(
                "hora-injustificada", "consultar_hora_actual", {}
            )

        self.assertEqual(resultado["estado"], "herramienta_no_autorizada")
        ejecutar.assert_not_called()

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
        self.assertEqual(resultado["datos_faltantes"], ["personas"])
        ejecutar.assert_not_called()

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
        ejecutar.assert_called_once()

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

    async def test_rechaza_varias_comprobaciones_de_disponibilidad_en_un_turno(self):
        self._datos_cliente()
        primera = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor"}
        segunda = {**primera, "hora": "21:30"}
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"disponible": True},
        ) as ejecutar:
            await self.orchestrator.procesar("primera-hora", "comprobar_disponibilidad", primera)
            resultado = await self.orchestrator.procesar("segunda-hora", "comprobar_disponibilidad", segunda)
        self.assertEqual(resultado["estado"], "datos_ambiguos")
        ejecutar.assert_called_once()

    def test_reconoce_comensales_en_peticion_natural_y_correccion_breve(self):
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar para 12 mañana a las dos en terraza"
        )
        self.assertEqual(self.orchestrator._personas_confirmadas_cliente, 12)
        self.orchestrator.registrar_turno_asistente("¿Y cuántas personas serían en total?")
        self.orchestrator.registrar_turno_cliente("12, te he dicho")
        self.assertEqual(self.orchestrator._personas_confirmadas_cliente, 12)

    async def test_respuesta_pues_para_seis_conserva_comensales_para_disponibilidad(self):
        self.orchestrator.registrar_turno_cliente(
            "Quiero reservar mañana a las nueve y media en el comedor"
        )
        self.orchestrator.registrar_turno_asistente("¿Para cuántas personas sería?")
        self.orchestrator.registrar_turno_cliente("Pues para seis.")

        self.assertEqual(self.orchestrator._personas_confirmadas_cliente, 6)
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

    async def test_aclaracion_de_noche_convierte_hora_de_doce_horas(self):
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
        self.assertEqual(ejecutar.call_args.args[1]["hora"], "21:00")

    def test_primer_turno_de_reserva_retiene_audio_aunque_aun_no_haya_propuesta(self):
        self.orchestrator.registrar_turno_cliente("Quiero reservar una mesa para mañana")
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

    async def test_telefono_del_llamante_sustituye_el_valor_del_modelo(self):
        self.orchestrator = LiveTurnOrchestrator(gestor=self.gestor, telefono_llamante="+34 684 633 443")
        self._datos_cliente()
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "600000000"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-sistema", "preparar_reserva", datos)

        self.assertNotIn("telefono", resultado["datos"])
        self.assertEqual(resultado["datos"]["telefono_origen"], "llamante")

    def test_telefono_llamante_tardio_actualiza_contexto_precalentado(self):
        self.orchestrator.actualizar_telefono_llamante("+34 684 633 443")
        self.assertEqual(self.orchestrator._telefono_llamante, "684633443")
        self.assertEqual(self.orchestrator._telefono_contacto, "684633443")
        self.assertEqual(self.orchestrator._telefono_origen, "llamante")

    async def test_preparar_acepta_telefono_interpretado_si_no_hay_caller_id(self):
        self.orchestrator.registrar_turno_cliente("A nombre de María, el viernes a las nueve para dos personas en comedor")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 2,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live", return_value={"disponible": True}):
            resultado = await self.orchestrator.procesar("telefono-inventado", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "propuesta_preparada")
        self.assertNotIn("telefono", resultado["datos"])
        self.assertEqual(resultado["datos"]["telefono_origen"], "cliente")

    async def test_disponibilidad_rechaza_comensales_no_dichos_por_cliente(self):
        self.orchestrator.registrar_turno_cliente("Para hoy a las tres y media")
        argumentos = {"fecha": "2026-08-29", "hora": "15:30", "personas": 1, "ubicacion": "Terraza"}

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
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

    async def test_preparar_reserva_exige_comensales_dichos_por_cliente(self):
        self.orchestrator.registrar_turno_cliente("A nombre de María, el viernes a las nueve en comedor")
        datos = {"fecha": "2026-08-28", "hora": "21:00", "personas": 1,
                 "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443"}

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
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


    async def test_disponibilidad_exige_zona_dicha_por_cliente(self):
        self.orchestrator.registrar_turno_cliente("El viernes a las nueve para dos personas")
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
        }

        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("zona-inventada", "comprobar_disponibilidad", argumentos)

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["ubicacion"])
        ejecutar.assert_not_called()

    async def test_disponibilidad_rechaza_zona_distinta_de_la_elegida(self):
        self.orchestrator.registrar_turno_cliente("El viernes a las nueve para dos personas en terraza")
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
        }

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("zona-distinta", "comprobar_disponibilidad", argumentos)

        self.assertEqual(resultado["estado"], "datos_inconsistentes")
        ejecutar.assert_not_called()

    async def test_dos_zonas_exigen_una_eleccion(self):
        self.orchestrator.registrar_turno_cliente(
            "El viernes a las nueve para dos personas, comedor o terraza"
        )
        argumentos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
        }

        with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
            resultado = await self.orchestrator.procesar("zona-ambigua", "comprobar_disponibilidad", argumentos)

        self.assertEqual(resultado["estado"], "datos_ambiguos")
        self.assertEqual(resultado["datos_faltantes"], ["ubicacion"])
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

    async def test_horas_alternativas_exigen_una_eleccion(self):
        frases = (
            "Para dos personas en comedor a las 8:30, 9 de la noche",
            "Para dos personas en comedor a las 20:30 o a las 21:00",
        )
        for indice, frase in enumerate(frases):
            with self.subTest(frase=frase):
                orchestrator = LiveTurnOrchestrator(gestor=self.gestor)
                orchestrator.registrar_turno_cliente(frase)
                argumentos = {
                    "fecha": "2026-08-28", "hora": "21:00", "personas": 2, "ubicacion": "Comedor",
                }
                with patch("alchify.voice.live.orchestrator.ejecutar_herramienta_live") as ejecutar:
                    resultado = await orchestrator.procesar(
                        f"hora-ambigua-{indice}", "comprobar_disponibilidad", argumentos
                    )
                self.assertEqual(resultado["estado"], "datos_ambiguos")
                self.assertEqual(resultado["datos_faltantes"], ["hora"])
                ejecutar.assert_not_called()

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

        self.assertEqual(ejecutar.call_count, 1)
        self.assertEqual(resultados[0]["hora_para_voz"], "las ocho y media de la noche")
        self.assertEqual(resultados[1]["estado"], "datos_ambiguos")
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

    async def test_preparar_reserva_exige_zona_dicha_por_cliente(self):
        self.orchestrator.registrar_turno_cliente("El viernes a las nueve para dos personas")
        datos = {
            "fecha": "2026-08-28", "hora": "21:00", "personas": 2,
            "ubicacion": "Comedor", "nombre": "María", "telefono": "684633443",
        }
        with patch(
            "alchify.voice.live.orchestrator.ejecutar_herramienta_live",
            return_value={"estado": "disponible", "disponible": True},
        ) as ejecutar:
            resultado = await self.orchestrator.procesar("preparar-zona-falsa", "preparar_reserva", datos)

        self.assertEqual(resultado["estado"], "datos_incompletos")
        self.assertEqual(resultado["datos_faltantes"], ["ubicacion"])
        ejecutar.assert_not_called()
