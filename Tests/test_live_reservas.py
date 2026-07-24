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
from main import procesar_turno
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
            cliente_texto=None,
            carta_md="carta",
            horario_md="horario",
            gestor=self.gestor,
            historial=[],
            logger=self.logs.append,
            procesador_turno=procesar_turno,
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
                return fecha.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró un día abierto")

    async def test_reserva_completa_conserva_estado_entre_tool_calls(self):
        mensajes = [
            "quiero reservar",
            self.fecha_abierta,
            "a las 14:00",
            "para 2 personas",
            "Pablo",
            "600123456",
        ]

        with patch("reservas.enviar_solicitud_confirmacion_async"), patch(
            "reservas.enviar_confirmacion_final_async"
        ):
            resultados = []
            for indice, mensaje in enumerate(mensajes):
                resultados.append(
                    await self.orchestrator.procesar(f"call-{indice}", mensaje)
                )

            self.assertEqual(resultados[0]["accion"], "PEDIR_FECHA")
            self.assertEqual(resultados[-1]["accion"], "ESPERAR_CODIGO")
            self.assertEqual(self.gestor.estado, "ESPERANDO_CODIGO")
            codigo = self.gestor.datos["codigo_confirmacion"]

            confirmado = await self.orchestrator.procesar(
                "call-confirmacion",
                f"confirmo {codigo}",
            )

        self.assertEqual(confirmado["accion"], "RESERVA_CONFIRMADA")
        self.assertEqual(confirmado["estado"], "INACTIVO")
        self.assertTrue(confirmado["finalizado"])
        self.assertIn("reserva confirmada", confirmado["texto"].lower())
        self.assertTrue(any("[LATENCIA]" in mensaje for mensaje in self.logs))


if __name__ == "__main__":
    unittest.main()