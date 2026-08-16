import os
import sys
import gc
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from db_manager import DBManager
from reservas import GestorReservas
from config import Config

class TestUbicacionesEdgeCases(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_alchi.db")
        self.schema_path = os.path.join(NUCLEO_PATH, "database", "schema.sql")
        
        # Redirigir la BD de producción a la temporal antes de crear GestorReservas
        self._orig_db_path = Config.DB_SQLITE_PATH
        Config.DB_SQLITE_PATH = self.db_path
        self._orig_schema_path = Config.SCHEMA_SQL_PATH
        Config.SCHEMA_SQL_PATH = self.schema_path
        self._orig_whatsapp = Config.WHATSAPP_ENABLED
        Config.WHATSAPP_ENABLED = False
        
        self.db = DBManager(self.db_path, self.schema_path)
        self._seed_mesas()
        
        self.gestor = GestorReservas(llm_client=None)
        self.gestor.servicio.db = self.db
        
        self.fecha_abierta = self._obtener_proximo_dia_abierto()
        self.fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)

    def tearDown(self):
        Config.DB_SQLITE_PATH = self._orig_db_path
        Config.SCHEMA_SQL_PATH = self._orig_schema_path
        Config.WHATSAPP_ENABLED = self._orig_whatsapp
        self.db = None
        self.gestor = None
        gc.collect()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _seed_mesas(self):
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.execute("DELETE FROM ubicaciones")
            
            conn.executemany(
                "INSERT INTO ubicaciones (id, nombre) VALUES (?, ?)",
                [("1", "Comedor"), ("2", "Terraza")]
            )
            
            conn.executemany(
                "INSERT INTO mesas (capacidad, ubicacion_id) VALUES (?, ?)",
                [
                    (4, "1"), (4, "1"), (4, "1"), (4, "1"), (4, "1"),
                    (2, "1"), (2, "1"), (2, "1"), (2, "1"), (2, "1"),
                    (4, "2"), (4, "2"), (4, "2"), (4, "2"), (4, "2")
                ]
            )
            conn.commit()

    def _obtener_proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró día abierto")

    def test_cambio_ubicacion_al_modificar(self):
        # 1. Crear reserva confirmada en el comedor
        res = self.db.crear_reserva_confirmada(
            self.fecha_iso, "14:00", 2, "Test1", "612345678", "1111", ubicacion_id="1"
        )
        self.assertTrue(res["ok"])
        reserva_id = res["reserva_id"]
        
        # Comprobamos que se guardó en comedor
        with self.db._get_connection() as conn:
            conn.row_factory = __import__('sqlite3').Row
            r = dict(conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone())
            self.assertEqual(r["ubicacion_id"], "1")

        # 2. Modificar la reserva para moverla a la terraza
        # Aunque son 2 personas, en la terraza hay una mesa de 4, por lo que debería valer
        exito = self.db.modificar_reserva_confirmada(
            reserva_id, self.fecha_iso, "14:00", 2, "2222", nueva_ubicacion="2"
        )
        self.assertTrue(exito)
        
        # Comprobamos el cambio en la base de datos
        with self.db._get_connection() as conn:
            conn.row_factory = __import__('sqlite3').Row
            r = dict(conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone())
            self.assertEqual(r["ubicacion_id"], "2")
            self.assertEqual(r["codigo_confirmacion"], "2222")
            
        # Comprobamos las mesas asignadas
        with self.db._get_connection() as conn:
            mesas_asignadas = [row[0] for row in conn.execute(
                "SELECT mesa_id FROM reservas_mesas WHERE reserva_id = ?", (reserva_id,)
            ).fetchall()]
            
            # Obtenemos un id de las mesas de la terraza (el asignado)
            # Como la query obtiene los id en el orden de mesas_asignadas, iteramos.
            mesas_terraza = [r[0] for r in conn.execute("SELECT id FROM mesas WHERE ubicacion_id = '2'").fetchall()]
            # Debe haber al menos una mesa de terraza en las asignadas
            self.assertTrue(any(mt in mesas_asignadas for mt in mesas_terraza))

    def test_alternativa_cross_ubicacion(self):
        # Ocupamos todo el comedor (30)
        self.db.crear_reserva_confirmada(
            self.fecha_iso, "14:00", 30, "Fake", "600000000", "0000", ubicacion_id="1"
        )
        
        # Simulamos que un usuario quiere reservar en el comedor a la misma hora para 2 personas
        self.gestor.procesar_turno("quiero reservar")
        self.gestor.procesar_turno(self.fecha_abierta)
        self.gestor.procesar_turno("14:00")
        self.gestor.procesar_turno("para 2")
        self.gestor.procesar_turno("en comedor")
        
        # Como está ocupado, debería ofrecerle la terraza a la misma hora
        self.assertEqual(self.gestor.estado, "OFRECIENDO_ALTERNATIVAS")
        self.assertEqual(len(self.gestor.alternativas), 1)
        self.assertIn("Terraza", self.gestor.alternativas[0])
        
    def test_lleno_total_busca_huecos_siguientes(self):
        # Llenamos TODO a las 14:00 (comedor 30 y terraza 20)
        self.db.crear_reserva_confirmada(self.fecha_iso, "14:00", 30, "Fake1", "600000000", "0001", ubicacion_id="1")
        self.db.crear_reserva_confirmada(self.fecha_iso, "14:00", 20, "Fake2", "600000000", "0002", ubicacion_id="2")
        
        # Intentamos reservar en comedor
        self.gestor.procesar_turno("quiero reservar")
        self.gestor.procesar_turno(self.fecha_abierta)
        self.gestor.procesar_turno("14:00")
        self.gestor.procesar_turno("para 2")
        self.gestor.procesar_turno("en comedor")
        
        # Debería ofrecerle las 15:00 en comedor (asumiendo que los turnos son de 1h y busca +30m en adelante)
        self.assertEqual(self.gestor.estado, "OFRECIENDO_ALTERNATIVAS")
        # Asegurarnos de que las alternativas no incluyan terraza a las 14:00, sino otras horas.
        self.assertTrue(all("14:00" not in alt for alt in self.gestor.alternativas))


if __name__ == "__main__":
    unittest.main()
