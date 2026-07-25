import gc
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from config import Config
from db_manager import DBManager
from reservas import GestorReservas
from NucleoAlchi.voice.live.orchestrator import LiveTurnOrchestrator


class TestLiveReservas(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.message_model_original = Config.MESSAGE_MODEL
        Config.MESSAGE_MODEL = "SMS"
        self.tmp_dir = tempfile.mkdtemp()
        db_path = os.path.join(self.tmp_dir, "live_reservas.db")
        schema_path = os.path.join(NUCLEO_PATH, "database", "schema.sql")
        self.db = DBManager(db_path, schema_path)
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.executemany(
                "INSERT INTO mesas (capacidad) VALUES (?)",
                [(2,), (2,), (4,), (4,), (6,)],
            )
            conn.commit()

        self.gestor = GestorReservas(llm_client=None)
        self.gestor.servicio.db = self.db
        self.logs = []
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor,
            logger=self.logs.append,
        )
        self.fecha_abierta = self._proximo_dia_abierto()

    def tearDown(self):
        Config.MESSAGE_MODEL = self.message_model_original
        self.orchestrator = None
        self.gestor = None
        self.db = None
        gc.collect()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    @staticmethod
    def _proximo_dia_abierto():
        for dias in range(1, 15):
            fecha = datetime.now() + timedelta(days=dias)
            if fecha.weekday() not in (0, 1):
                return fecha.strftime("%Y-%m-%d")
        raise RuntimeError("No se encontró un día abierto")

    async def test_flujo_reserva_live_tool_calling(self):
        with patch("NucleoAlchi.message.mensajeria.enviar_solicitud_confirmacion_async"), patch(
            "NucleoAlchi.message.mensajeria.enviar_confirmacion_final_async"
        ):
            # 1. Comprobar disponibilidad
            res_disp = await self.orchestrator.procesar(
                "call-1",
                "comprobar_disponibilidad",
                {"fecha": self.fecha_abierta, "hora": "14:00", "personas": 2}
            )
            self.assertTrue(res_disp.get("disponible", False), f"Disponibilidad falló: {res_disp}")

            # 2. Crear reserva pendiente
            res_crear = await self.orchestrator.procesar(
                "call-2",
                "crear_reserva_pendiente",
                {"fecha": self.fecha_abierta, "hora": "14:00", "personas": 2, "nombre": "Pablo", "telefono": "600123456"}
            )
            self.assertTrue(res_crear.get("exito", False), f"Crear reserva falló: {res_crear}")

            # Extraer código de la base de datos para confirmar
            with self.db._get_connection() as conn:
                fila = conn.execute("SELECT codigo_confirmacion FROM reservas WHERE telefono = '600123456' AND estado = 'pendiente'").fetchone()
            self.assertIsNotNone(fila)
            codigo = fila[0]

            # 3. Confirmar reserva
            res_conf = await self.orchestrator.procesar(
                "call-3",
                "confirmar_codigo_reserva",
                {"codigo": codigo}
            )
            self.assertTrue(res_conf.get("exito", False), f"Confirmar reserva falló: {res_conf}")


if __name__ == "__main__":
    unittest.main()