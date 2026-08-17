import unittest
import os
import sys
import gc
import shutil
import tempfile
import threading
import sqlite3
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
from fastapi.testclient import TestClient

from alchify.database import DBManager
from alchify.reservations import GestorReservas
from alchify.llm.client import obtener_cliente
from alchify.telephony.server import app
import alchify.telephony.server as telefonia_server

from alchify.config import Config
HAS_GEMINI = bool(Config.GCP_PROJECT_ID)
RUN_EXTERNAL_TESTS = os.getenv("RUN_EXTERNAL_TESTS") == "1"

class TestIntegracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        
    def setUp(self):
        # 1. Aislamiento de BD
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_alchi_integracion.db")
        self.schema_path = os.path.join(PROJECT_ROOT, "alchify", "database", "schema.sql")
        
        self.db = DBManager(self.db_path, self.schema_path)
        self._seed_mesas()
        
        # Patch the global DB in telefonia_server
        self.db_patcher = patch.object(telefonia_server, 'DB_WHATSAPP', self.db)
        self.db_patcher.start()
        
        # Patch messaging functions to avoid real external requests
        self.patch_enviar_solicitud = patch('alchify.telephony.server.whatsapp_enviar_directo')
        self.mock_whatsapp_directo = self.patch_enviar_solicitud.start()
        
        self.patch_confirmacion_final = patch('alchify.telephony.server.enviar_comprobante_reserva_async')
        self.mock_comprobante = self.patch_confirmacion_final.start()
        
        self.patch_cancelacion = patch('alchify.telephony.server.enviar_cancelacion_async')
        self.mock_cancelacion = self.patch_cancelacion.start()
        
        # Client for local manager tests
        self.llm_client = obtener_cliente() if HAS_GEMINI else MagicMock()
        
        self.gestor = GestorReservas(llm_client=self.llm_client)
        self.gestor.servicio.db = self.db
        
        self.fecha_abierta = self._obtener_proximo_dia_abierto()
        
    def tearDown(self):
        self.db_patcher.stop()
        self.patch_enviar_solicitud.stop()
        self.patch_confirmacion_final.stop()
        self.patch_cancelacion.stop()
        self.db = None
        self.gestor = None
        gc.collect()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _seed_mesas(self):
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.executemany(
                "INSERT INTO mesas (capacidad, ubicacion_id) VALUES (?, ?)",
                [(2, "1"), (2, "1"), (4, "1"), (4, "1"), (6, "1")] # Total = 18 personas
            )
            conn.commit()

    def _obtener_proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró día abierto")
        
    def _forzar_reserva_confirmada(self, telefono="whatsapp:+34600111222"):
        fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)
        codigo = "1234"
        res = self.db.crear_reserva_confirmada(fecha_iso, "14:00", 2, "TestUser", telefono, codigo)
        return res["reserva_id"]
        
    def _get_reserva(self, reserva_id):
        with self.db._get_connection() as conn:
            prev = conn.row_factory
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone()
            conn.row_factory = prev
            return dict(row) if row else None

    # ==========================
    # LLM INTEGRATION TESTS
    # ==========================
    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_01_reserva_limpia(self):
        respuesta = self.gestor.procesar_turno(f"Hola, buenas. Quería reservar una mesa para cenar el {self.fecha_abierta} a las 21:00. Somos 4 personas, me llamo Carlos y mi teléfono es el 600123456.")
        
        # Enviar confirmación manual si el LLM extrajo bien pero el sistema pide validar
        if self.gestor.estado in ["CONFIRMANDO_CREACION", "CONFIRMANDO_DATOS"]:
            self.gestor.procesar_turno("sí, confirma")
            
        fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)
        with self.db._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM reservas WHERE fecha = ?", (fecha_iso,)).fetchall()
            reservas = [dict(r) for r in rows]
        
        self.assertTrue(len(reservas) >= 1)
        reserva = reservas[-1]
        self.assertEqual(reserva["estado"], "confirmada")
        self.assertIn("CARLOS", reserva["nombre"].upper())
        self.assertEqual(reserva["personas"], 4)

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_02_cancelacion_llm(self):
        res_id = self._forzar_reserva_confirmada("600111222")
        reserva = self._get_reserva(res_id)
        
        self.gestor.procesar_turno("Tengo un imprevisto, quiero cancelar mi reserva.")
        self.assertEqual(self.gestor.estado, "PIDIENDO_CODIGO_MC")
        self.gestor.procesar_turno(f"Es la {reserva['codigo_confirmacion']}")
        self.gestor.procesar_turno("Sí, cancela")
        
        r_db = self._get_reserva(res_id)
        self.assertEqual(r_db["estado"], "cancelada")

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_03_modificacion_llm(self):
        res_id = self._forzar_reserva_confirmada("600111222")
        reserva = self._get_reserva(res_id)
        
        self.gestor.procesar_turno("Quiero modificar mi reserva")
        self.assertEqual(self.gestor.estado, "PIDIENDO_CODIGO_MC")
        
        self.gestor.procesar_turno(reserva["codigo_confirmacion"])
        self.assertEqual(self.gestor.estado, "RECOPILANDO_DATOS_MODIFICACION")
        
        self.gestor.procesar_turno("finalmente seremos 4 personas")
        self.assertEqual(self.gestor.estado, "CONFIRMANDO_MODIFICACION")
        
        self.gestor.procesar_turno("sí, confirmo")
        
        r_db = self._get_reserva(res_id)
        self.assertEqual(r_db["personas"], 4)
        self.assertEqual(r_db["estado"], "confirmada")

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_04_context_switching_rag(self):
        self.gestor.procesar_turno(f"Quería reservar el {self.fecha_abierta}")
        respuesta = self.gestor.procesar_turno("Oye, ¿hacéis menú degustación?")
        
        self.assertIsInstance(respuesta, dict)
        self.assertEqual(respuesta.get("tipo"), "interrupcion")
        
        # Mantiene la fecha
        self.assertEqual(self.gestor.datos["fecha"], self.fecha_abierta)

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_09_alucinacion_llm(self):
        self.gestor.procesar_turno("Quiero reservar 5 billones de mesas en Júpiter para ayer a las 38:00")
        self.assertIn(self.gestor.estado, ["PIDIENDO_FECHA", "PIDIENDO_HORA", "PIDIENDO_PERSONAS", "INACTIVO"])

    # ==========================
    # WEBHOOK FASTAPI TESTS
    # ==========================
    def test_int_05_webhook_texto_generico_con_reserva_activa(self):
        reserva_id = self._forzar_reserva_confirmada("whatsapp:+34600111222")
        
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34600111222",
            "Body": "hola qué tal"
        })
        self.assertEqual(response.status_code, 200)
        
        res_db = self._get_reserva(reserva_id)
        self.assertEqual(res_db["estado"], "confirmada")
        args = self.mock_whatsapp_directo.call_args[0]
        self.assertIn("Tu reserva ya está confirmada", args[1])

    def test_int_06_webhook_cancelar(self):
        reserva_id = self._forzar_reserva_confirmada("whatsapp:+34600111222")
        
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34600111222",
            "Body": "CANCELAR"
        })
        self.assertEqual(response.status_code, 200)
        
        res_db = self._get_reserva(reserva_id)
        self.assertEqual(res_db["estado"], "cancelada")
        self.mock_cancelacion.assert_called_once()

    def test_int_07_webhook_desconocido(self):
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34999999999",
            "Body": "CANCELAR"
        })
        self.assertEqual(response.status_code, 200)
        self.mock_whatsapp_directo.assert_called_with("whatsapp:+34999999999", "No hemos encontrado ninguna reserva activa para cancelar con este número de teléfono.")

    def test_int_08_webhook_basura(self):
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34999999999",
            "Body": "jajajaja patatas"
        })
        self.assertEqual(response.status_code, 200)
        
        args = self.mock_whatsapp_directo.call_args[0]
        self.assertIn("No hemos entendido tu mensaje", args[1])

    # ==========================
    # CONCURRENCY TEST
    # ==========================
    def test_int_10_race_condition(self):
        # 1. Dejar 1 sola mesa libre (capacidad 2)
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.execute("INSERT INTO mesas (id, capacidad, ubicacion_id) VALUES (1, 2, '1')")
            conn.commit()
            
        fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)
        
        reservas_cods = [f"RACE{i}" for i in range(5)]
        resultados_exito = []
        
        def intentar_confirmar(idx, codigo):
            try:
                res = self.db.crear_reserva_confirmada(fecha_iso, "14:00", 2, f"Usuario{idx}", f"60000000{idx}", codigo)
                if res.get("ok"):
                    resultados_exito.append(codigo)
            except Exception:
                pass
                
        hilos = []
        for i, r in enumerate(reservas_cods):
            t = threading.Thread(target=intentar_confirmar, args=(i, r))
            hilos.append(t)
            
        for t in hilos: t.start()
        for t in hilos: t.join()
        
        # Validar si hubo double booking
        # En SQLite por defecto, sin UNIQUE CONSTRAINT o transacciones EXCLUSIVE, 
        # esto podría haber fallado (double booking) o funcionado.
        with self.db._get_connection() as conn:
            reservas_mesas_count = conn.execute("SELECT COUNT(*) FROM reservas_mesas WHERE fecha = ?", (fecha_iso,)).fetchone()[0]
            
        # El requerimiento RNF-3 pide consistencia transaccional.
        # Imprimimos cuántos triunfaron:
        print(f"[{len(resultados_exito)}/5] Hilos triunfaron en la carrera concurrente.")
        
        # Si falló la integridad (double booking) el número será > 1
        # Lo usaremos para documentar en el walkthrough si necesitamos un FIX en la base de datos.
        self.assertLessEqual(len(resultados_exito), 1, "VULNERABILIDAD RNF-3: Se produjo Double Booking por falta de constraint en base de datos.")
        self.assertEqual(reservas_mesas_count, 1, "VULNERABILIDAD RNF-3: Múltiples filas en reservas_mesas para la misma mesa.")

if __name__ == "__main__":
    unittest.main()
