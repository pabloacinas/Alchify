import os
import gc
import shutil
import tempfile
import sys
import unittest
from datetime import datetime, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from db_manager import DBManager
from reservas import GestorReservas


class TestAsignacionMultiMesas(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_alchi.db")
        self.schema_path = os.path.join(os.path.dirname(__file__), "..", "NucleoAlchi", "database", "schema.sql")

        # Redirigir la BD de producción a la temporal para que GestorReservas no la abra
        from config import Config
        self._orig_db_path = Config.DB_SQLITE_PATH
        Config.DB_SQLITE_PATH = self.db_path
        self._orig_schema_path = Config.SCHEMA_SQL_PATH
        Config.SCHEMA_SQL_PATH = self.schema_path
        self._orig_whatsapp = Config.WHATSAPP_ENABLED
        Config.WHATSAPP_ENABLED = False

        self.db = DBManager(self.db_path, self.schema_path)
        self._seed_mesas()

    def tearDown(self):
        from config import Config
        Config.DB_SQLITE_PATH = self._orig_db_path
        Config.SCHEMA_SQL_PATH = self._orig_schema_path
        Config.WHATSAPP_ENABLED = self._orig_whatsapp
        self.db = None
        gc.collect()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _seed_mesas(self):
        # Distribucion pedida: 2x2, 3x4, 1x6
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM reservas_mesas")
            conn.execute("DELETE FROM reservas")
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

    def _proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%Y-%m-%d"), futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontro un dia abierto")

    def test_combinacion_9_personas(self):
        fecha_iso, _ = self._proximo_dia_abierto()
        combo = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 9, ubicacion_id="1")

        self.assertTrue(combo)
        
        # Necesita 3 mesas de comedor para llegar a 9 (ej: 4, 4, 2 -> 10, o 4, 4, 4 -> 12). 
        # El algoritmo prioriza menor exceso, así que (4, 4, 2) suma 10.
        capacidades = sorted([m["capacidad"] for m in combo])
        self.assertEqual(capacidades, [2, 4, 4])

    def test_sin_capacidad_devuelve_vacio(self):
        fecha_iso, _ = self._proximo_dia_abierto()
        # Capacidad total es 50, pedimos 100 para asegurar que falla
        combo = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 100)
        self.assertEqual(combo, [])

    def test_crear_reserva_con_varias_mesas_bloquea_franja(self):
        fecha_iso, _ = self._proximo_dia_abierto()
        # En comedor hay capacidad total 30. Reservamos 15
        combo = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 15, ubicacion_id="1")
        mesa_ids = [m["id"] for m in combo]

        ok = self.db.crear_reserva_con_mesas(
            fecha_iso=fecha_iso,
            hora_inicio="14:00",
            personas=13,
            nombre="Grupo Grande",
            telefono="600000001",
            mesa_ids=mesa_ids,
        )

        self.assertTrue(ok)

        # Ahora en comedor quedan 15 (de 30 iniciales). 
        # Intentar reservar para 16 personas en comedor debería fallar.
        combo2 = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 16, ubicacion_id="1")
        self.assertEqual(combo2, [])

    def test_huecos_alternativos_con_multi_mesa(self):
        fecha_iso, _ = self._proximo_dia_abierto()
        combo = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 25, ubicacion_id="1")
        mesa_ids = [m["id"] for m in combo]

        self.db.crear_reserva_con_mesas(
            fecha_iso=fecha_iso,
            hora_inicio="14:00",
            personas=25,
            nombre="Grupo Grande",
            telefono="600000002",
            mesa_ids=mesa_ids,
        )

        alternativas = self.db.buscar_huecos_alternativos(fecha_iso, "14:00", 15, ubicacion_id="1")
        self.assertIn("15:00", alternativas)

    def test_flujo_gestor_reservas_confirma_con_varias_mesas(self):
        _, fecha_humano = self._proximo_dia_abierto()

        gestor = GestorReservas(llm_client=None)
        gestor.servicio.db = self.db

        gestor.procesar_turno("quiero reservar")
        gestor.procesar_turno(fecha_humano)
        gestor.procesar_turno("14:00")
        gestor.procesar_turno("para 9")
        gestor.procesar_turno("en comedor")
        gestor.procesar_turno("Pablo")
        respuesta = gestor.procesar_turno("612345678")
        self.assertIn("revisa tus datos", respuesta.lower())

        respuesta_conf = gestor.procesar_turno("sí, son correctos")
        self.assertIn("confirmada", respuesta_conf.lower())


if __name__ == "__main__":
    unittest.main()
