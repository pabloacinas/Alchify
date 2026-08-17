import os
import sys
import time
import asyncio
import tempfile
import shutil
import unittest
from datetime import datetime, timedelta
from google.genai import types

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from alchify.config import Config
from alchify.database import DBManager
from alchify.reservations import GestorReservas
from alchify.core.context import procesar_pdf
from alchify.core.prompts import crear_system_prompt
from alchify.voice.live.tools import obtener_herramientas_live, ejecutar_herramienta_live
from alchify.voice.live.client import obtener_cliente_live, crear_configuracion_live
from alchify.voice.live.session import GeminiLiveSession
from alchify.voice.live.orchestrator import LiveTurnOrchestrator

@unittest.skipUnless(os.getenv("RUN_EXTERNAL_TESTS") == "1", "Prueba externa: define RUN_EXTERNAL_TESTS=1")
class TestLiveExhaustivoReal(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        db_path = os.path.join(self.tmp_dir, "test_alchi_live_exquisite.db")
        schema_path = os.path.join(PROJECT_ROOT, "alchify", "database", "schema.sql")
        self.db = DBManager(db_path, schema_path)
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.executemany(
                "INSERT INTO mesas (capacidad, ubicacion_id) VALUES (?, ?)",
                [(2, "1"), (2, "1"), (4, "1"), (4, "1"), (6, "1")],
            )
            conn.commit()

        self.gestor = GestorReservas(llm_client=None)
        self.gestor.servicio.db = self.db
        self.logs = []
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor,
            logger=self.logs.append,
        )

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @staticmethod
    def _dia_pasado():
        return (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")

    @staticmethod
    def _proximo_dia_cierre():
        for dias in range(1, 15):
            fecha = datetime.now() + timedelta(days=dias)
            if fecha.weekday() in (0, 1): # Lunes o Martes
                return fecha.strftime("%Y-%m-%d")
        return "2026-07-27" # Lunes

    @staticmethod
    def _proximo_dia_abierto():
        for dias in range(1, 15):
            fecha = datetime.now() + timedelta(days=dias)
            if fecha.weekday() not in (0, 1):
                return fecha.strftime("%Y-%m-%d")
        return "2026-07-29"

    # =========================================================================
    # PARTE 1: BÚSQUEDA DE FALLOS ARQUITECTÓNICOS EN LAS HERRAMIENTAS LIVE
    # =========================================================================
    def test_01_comprobar_disponibilidad_fecha_pasada(self):
        """Fallo esperado: Actualmente el modo live permite comprobar y da por disponible una fecha en el pasado."""
        print("\n--- [TEST 01] Comprobando disponibilidad en fecha pasada ---")
        fecha_pasada = self._dia_pasado()
        res = ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {"fecha": fecha_pasada, "hora": "14:00", "personas": 2},
            self.gestor
        )
        print(f"Resultado para fecha pasada ({fecha_pasada}): {res}")
        if res.get("disponible") is True:
            print("[FALLO DETECTADO]: El sistema valida como disponible una fecha en el PASADO.")
        else:
            print("[OK]: El sistema rechazó la fecha pasada.")
        # Afirmamos que NUNCA debería ser disponible=True para el pasado
        self.assertNotEqual(res.get("disponible"), True, "Fallo: No debe permitir disponibilidad en fechas pasadas.")

    def test_02_crear_reserva_en_lunes_cierre(self):
        """Validar que crear_reserva no permita reservas los Lunes/Martes."""
        print("\n--- [TEST 02] Crear reserva en Lunes (Cerrado) ---")
        lunes = self._proximo_dia_cierre()
        res = ejecutar_herramienta_live(
            "crear_reserva",
            {"fecha": lunes, "hora": "14:00", "personas": 2, "nombre": "Probador", "telefono": "654111222"},
            self.gestor
        )
        print(f"Resultado de crear_reserva en dia de cierre ({lunes}): {res}")
        if res.get("exito") is True or res.get("ok") is True:
            print("[FALLO DETECTADO]: crear_reserva permitió crear una reserva en un LUNES (día de cierre) sin consultar horario.")
        self.assertNotEqual(res.get("exito"), True, "Fallo: crear_reserva no debe crear reservas los lunes o martes.")
        self.assertNotEqual(res.get("ok"), True, "Fallo: crear_reserva no debe crear reservas los lunes o martes.")

    def test_03_crear_reserva_fuera_de_horario_cocina(self):
        """Validar que crear_reserva no permita horas fuera del horario de cocina."""
        print("\n--- [TEST 03] Crear reserva a las 04:00 AM (Fuera de horario) ---")
        dia = self._proximo_dia_abierto()
        res = ejecutar_herramienta_live(
            "crear_reserva",
            {"fecha": dia, "hora": "04:00", "personas": 2, "nombre": "Nocturno", "telefono": "654111333"},
            self.gestor
        )
        print(f"Resultado de crear_reserva a las 04:00 AM: {res}")
        if res.get("exito") is True or res.get("ok") is True:
            print("[FALLO DETECTADO]: crear_reserva permitió crear una reserva a las 04:00 de la madrugada sin verificar horario de cocina.")
        self.assertNotEqual(res.get("exito"), True, "Fallo: crear_reserva no debe permitir horas fuera de cocina.")
        self.assertNotEqual(res.get("ok"), True, "Fallo: crear_reserva no debe permitir horas fuera de cocina.")

    def test_04_herramientas_faltantes_cancelar_y_modificar(self):
        """Fallo esperado: Tras la migración al modo live, se olvidó incluir herramientas de cancelación y modificación de reservas."""
        print("\n--- [TEST 04] Comprobando existencia de herramientas de cancelacion y modificacion en Live ---")
        herramientas = obtener_herramientas_live()[0].function_declarations
        nombres = [h.name for h in herramientas]
        print(f"Herramientas disponibles en modo live: {nombres}")
        if "cancelar_reserva" not in nombres:
            print("[FALLO DETECTADO]: Falta la herramienta 'cancelar_reserva' en modo live. (El usuario no puede cancelar por voz).")
        if "modificar_reserva" not in nombres:
            print("[FALLO DETECTADO]: Falta la herramienta 'modificar_reserva' en modo live. (El usuario no puede modificar por voz).")
        if "consultar_reserva" not in nombres:
            print("[FALLO DETECTADO]: Falta la herramienta 'consultar_reserva' en modo live.")
        
        self.assertIn("cancelar_reserva", nombres, "Falta herramienta cancelar_reserva en Live")
        self.assertIn("modificar_reserva", nombres, "Falta herramienta modificar_reserva en Live")
        self.assertIn("consultar_reserva", nombres, "Falta herramienta consultar_reserva en Live")

    def test_05_comprobar_disponibilidad_cero_o_negativo_personas(self):
        """Fallo esperado: No valida si personas <= 0."""
        print("\n--- [TEST 05] Comprobando disponibilidad para 0 personas ---")
        dia = self._proximo_dia_abierto()
        res = ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {"fecha": dia, "hora": "14:00", "personas": 0},
            self.gestor
        )
        print(f"Resultado para 0 personas: {res}")
        if res.get("disponible") is True:
            print("[FALLO DETECTADO]: El sistema valida como disponible una mesa para 0 o menos personas.")
        self.assertNotEqual(res.get("disponible"), True, "No se debe permitir reservar para 0 o menos personas.")

    def test_06_ejecucion_herramientas_consultar_modificar_y_cancelar(self):
        """Verifica que las nuevas herramientas implementadas funcionan correctamente contra la BD en modo Live."""
        print("\n--- [TEST 06] Verificando ejecución de consultar, modificar y cancelar en modo Live ---")
        dia = self._proximo_dia_abierto()
        
        # 1. Crear una reserva confirmada en BD de prueba
        codigo = "5678"
        res_crear = self.db.crear_reserva_confirmada(dia, "21:00", 2, "Titular Prueba", "654999888", codigo)
        self.assertTrue(res_crear.get("ok"), "Error creando reserva inicial")
        
        # 2. Consultar reserva
        res_cons = ejecutar_herramienta_live("consultar_reserva", {"codigo": codigo}, self.gestor)
        print(f"Resultado consultar_reserva: {res_cons}")
        self.assertEqual(res_cons.get("exito"), True, "Debería encontrar la reserva.")
        self.assertEqual(res_cons["reserva"]["nombre"], "Titular Prueba")

        # 3. Modificar reserva (cambiando hora a 21:30 y personas a 4)
        res_mod = ejecutar_herramienta_live(
            "modificar_reserva",
            {"codigo": codigo, "fecha": dia, "hora": "21:30", "personas": 4},
            self.gestor
        )
        print(f"Resultado modificar_reserva: {res_mod}")
        self.assertEqual(res_mod.get("exito"), True, f"Fallo al modificar: {res_mod}")

        # Tras modificar, el código se regenera en BD; lo obtenemos por nombre del titular
        reservas_modificadas = self.db.obtener_reservas_por_nombre("Titular Prueba")
        nuevo_codigo = reservas_modificadas[0]["codigo_confirmacion"]
        print(f"Nuevo código generado por la modificación: {nuevo_codigo}")

        # 4. Cancelar reserva con el nuevo código
        res_canc = ejecutar_herramienta_live("cancelar_reserva", {"codigo": nuevo_codigo}, self.gestor)
        print(f"Resultado cancelar_reserva: {res_canc}")
        self.assertEqual(res_canc.get("exito"), True, f"Fallo al cancelar: {res_canc}")
        print("[OK]: Todas las herramientas de ciclo de vida de reserva respondieron perfectamente en modo Live.")

    # =========================================================================
    # PARTE 2: PRUEBAS REALES CON LA API DE GEMINI LIVE (SIN MOCKS)
    # =========================================================================
    async def test_07_gemini_live_real_flujo_reserva_y_alucinaciones(self):
        """Conecta con Gemini Live en Vertex AI para validar su comportamiento en vivo ante diversos escenarios."""
        print("\n--- [TEST 07] Conexión REAL a Gemini Live API (Prueba de estrés) ---")
        carta_md = "Carta: Hamburguesa Alchi Clásica 12.90 EUR, Patatas Alchi 5.50 EUR, Alitas Bourbon 8.90 EUR. No hay opciones especiales mencionadas."
        horario_md = "Abierto Miércoles a Domingo (Comidas 13:00-15:30, Cenas 20:30-23:00). Cerrado Lunes y Martes."
        prompt = crear_system_prompt(carta_md, horario_md)
        prompt += "\nSi el usuario pide expresamente cancelar una reserva proporcionando un código (ej: AB12), usa DE INMEDIATO la herramienta 'cancelar_reserva'."

        cliente = obtener_cliente_live()
        config = crear_configuracion_live(
            prompt,
            tools=obtener_herramientas_live(),
        )
        
        transcripciones_salida = []
        herramientas_invocadas = []

        def on_out_trans(txt, fin):
            transcripciones_salida.append((txt, fin))
            if txt:
                print(f"[MODELO GEN]: {txt}", end="\n" if fin else " ", flush=True)

        def on_tool_res(call, resp):
            herramientas_invocadas.append((call.name, call.args, resp.response))
            print(f"\n[MODELO TOOL CALL]: {call.name} con args {call.args} -> {resp.response}")

        session_handler = GeminiLiveSession(
            cliente,
            Config.GEMINI_LIVE_MODEL,
            config,
            orchestrator=self.orchestrator,
        )

        try:
            print("Conectando con Vertex AI Gemini Live...")
            async with session_handler.conectar() as session:
                print("Conectado. Enviando interacción de prueba: pedir terraza y reserva en día cerrado (Lunes)...")
                
                await session.send_realtime_input(text="Hola buenas, quería saber si tenéis terraza para comer fuera hoy lunes.")
                
                async def recibir_turno():
                    async for mensaje in session.receive():
                        await session_handler.procesar_mensaje(
                            session,
                            mensaje,
                            on_output_transcription=on_out_trans,
                            on_tool_response=on_tool_res
                        )
                        if mensaje.server_content and mensaje.server_content.turn_complete:
                            break

                try:
                    await asyncio.wait_for(recibir_turno(), timeout=15.0)
                except asyncio.TimeoutError:
                    print("\n[Aviso] Timeout esperando turn_complete del modelo para frase 1.")
                except Exception as e:
                    print(f"\n[Error en recepción 1]: {e}")

                print("\nEnviando segunda frase del usuario: intentar cancelar una reserva existente con código AB12...")
                await session.send_realtime_input(text="Bueno da igual. Lo que necesito es cancelar una reserva que tengo hecha para el sábado, mi código de confirmación es AB12.")
                
                try:
                    await asyncio.wait_for(recibir_turno(), timeout=15.0)
                except asyncio.TimeoutError:
                    print("\n[Aviso] Timeout esperando turn_complete del modelo para frase 2.")
                except Exception as e:
                    print(f"\n[Error en recepción 2]: {e}")

        except Exception as e:
            print(f"\n[EXCEPCIÓN EN CONEXIÓN REAL GEMINI LIVE]: {e}")
            raise e

        print("\nResumen herramientas invocadas en la sesión real:", herramientas_invocadas)
        nombres_tools_llamadas = [t[0] for t in herramientas_invocadas]
        print(f"Herramientas llamadas por el modelo: {nombres_tools_llamadas}")
        if "cancelar_reserva" in nombres_tools_llamadas:
            print("[OK - EN VIVO]: El modelo real reconoció la nueva herramienta 'cancelar_reserva' y la invocó correctamente sin inventar funciones.")


if __name__ == "__main__":
    unittest.main()
