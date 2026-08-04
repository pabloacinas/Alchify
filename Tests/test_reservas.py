import unittest
import os
import sys
import gc
import shutil
import tempfile
import json
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from reservas import GestorReservas
from db_manager import DBManager
from config import Config

class TestReservasUnitarias(unittest.TestCase):

    def setUp(self):
        self.original_message_model = Config.MESSAGE_MODEL
        Config.MESSAGE_MODEL = "SMS"
        # 1. Aislamiento de BD
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_alchi.db")
        self.schema_path = os.path.join(NUCLEO_PATH, "database", "schema.sql")
        
        self.db = DBManager(self.db_path, self.schema_path)
        self._seed_mesas()
        
        # 2. Mock del cliente LLM (None por defecto para usar Regex)
        self.mock_llm_client = None
        
        # 3. Inicializar gestor inyectando dependencias
        self.gestor = GestorReservas(llm_client=self.mock_llm_client)
        self.gestor.servicio.db = self.db
        
        self.fecha_abierta = self._obtener_proximo_dia_abierto()

    def tearDown(self):
        Config.MESSAGE_MODEL = self.original_message_model
        self.db = None
        self.gestor = None
        gc.collect()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _seed_mesas(self):
        with self.db._get_connection() as conn:
            conn.execute("DELETE FROM mesas")
            conn.executemany(
                "INSERT INTO mesas (capacidad) VALUES (?)",
                [(2,), (2,), (4,), (4,), (6,)]
            )
            conn.commit()

    def _obtener_proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró día abierto")

    # PU-01: Extracción directa de datos
    def test_pu_01_extraccion_directa(self):
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas")
        self.assertEqual(self.gestor.datos["fecha"], self.fecha_abierta)
        self.assertEqual(self.gestor.datos["hora"], "14:00")
        self.assertEqual(self.gestor.datos["personas"], 2)
        self.assertIn(self.gestor.estado, ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"])

    # PU-02: Tolerancia al desorden y ruido
    def test_pu_02_tolerancia_ruido(self):
        self.gestor.procesar_turno("Para 4 personas.")
        self.assertEqual(self.gestor.datos["personas"], 4)
        
        self.gestor.procesar_turno("quiero reservar")
        self.assertEqual(self.gestor.estado, "PIDIENDO_FECHA")
        
        self.gestor.procesar_turno(f"el {self.fecha_abierta}")
        self.assertEqual(self.gestor.estado, "PIDIENDO_HORA")
        
        self.gestor.procesar_turno("mejor a las 21:00")
        self.assertEqual(self.gestor.datos["hora"], "21:00")
        self.assertIn(self.gestor.estado, ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"])

    # PU-06: Huecos Alternativos
    def test_pu_06_huecos_alternativos(self):
        # Llenar todas las mesas a las 14:00 (capacidad = 2+2+4+4+6 = 18)
        fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)
        mesas = self.db.encontrar_combinacion_mesas_disponibles(fecha_iso, "14:00", 18)
        self.db.crear_reserva_con_mesas(fecha_iso, "14:00", 18, "Grupo Fake", "600111222", [m["id"] for m in mesas])
        
        # Intentar reservar a las 14:00
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas")
        
        self.assertIn(self.gestor.estado, ["OFRECIENDO_ALTERNATIVAS", "PIDIENDO_NOMBRE"])

    # PU-07: Cancelación y Modificación
    def _preparar_reserva_confirmada(self, nombre="Juan", hora="14:00"):
        self.gestor.procesar_turno("quiero reservar")
        self.gestor.procesar_turno(self.fecha_abierta)
        self.gestor.procesar_turno(hora)
        self.gestor.procesar_turno("2")
        self.gestor.procesar_turno(nombre)
        self.gestor.procesar_turno("600123456")
        self.gestor.procesar_turno("sí, son correctos")
        codigo = getattr(self.gestor, "ultimo_codigo_confirmacion", None)
        return codigo

    def test_pu_07_cancelacion(self):
        codigo = self._preparar_reserva_confirmada()
        self.gestor.procesar_turno("quiero cancelar")
        self.assertEqual(self.gestor.estado, "PIDIENDO_CODIGO_MC")
        
        self.gestor.procesar_turno(codigo)
        self.assertEqual(self.gestor.estado, "CONFIRMANDO_CANCELACION")
        
        respuesta = self.gestor.procesar_turno("si")
        self.assertIn("cancelada", respuesta.lower())
        self.assertEqual(self.gestor.estado, "INACTIVO")

    def test_pu_07_modificacion(self):
        codigo = self._preparar_reserva_confirmada(hora="14:00")
        self.gestor.procesar_turno("quiero modificar mi reserva")
        self.gestor.procesar_turno(codigo)
        self.assertEqual(self.gestor.estado, "RECOPILANDO_DATOS_MODIFICACION")
        
        self.gestor.procesar_turno("quiero cambiarlo a las 15:00")
        self.assertEqual(self.gestor.estado, "CONFIRMANDO_MODIFICACION")
        
        respuesta = self.gestor.procesar_turno("sí, confirmo")
        self.assertIn("confirmada", respuesta.lower())

    # PU-08: Context Switching (Interrupción)
    @patch("reservas.generar_respuesta")
    def test_pu_08_context_switching(self, mock_llm):
        # 1. Pide hora y personas (Usará Regex por defecto)
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas")
        self.assertIn(self.gestor.estado, ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"])
        
        # 2. El usuario hace una pregunta random. Activamos el LLM para procesar esto.
        self.gestor.llm_client = MagicMock()
        mock_llm.return_value = json.dumps({
            "intencion_reserva": False,
            "fecha": None, "hora": None, "personas": None,
            "nombre": None, "telefono": None
        })
        
        respuesta = self.gestor.procesar_turno("¿Tenéis opciones celíacas?")
        
        self.assertIsInstance(respuesta, dict)
        self.assertEqual(respuesta.get("tipo"), "interrupcion")
        self.assertEqual(respuesta.get("pregunta"), "¿Tenéis opciones celíacas?")
        
        # Verificamos que no ha perdido los datos
        self.assertEqual(self.gestor.datos["hora"], "14:00")
        self.assertEqual(self.gestor.datos["personas"], 2)
        
        # 3. Continúa el flujo
        mock_llm.return_value = json.dumps({
            "intencion_reserva": True,
            "fecha": None, "hora": None, "personas": None,
            "nombre": "Pablo", "telefono": None
        })
        self.gestor.procesar_turno("Me llamo Pablo")
        self.assertEqual(self.gestor.datos["nombre"], "Pablo")
        self.assertIn(self.gestor.estado, ["PIDIENDO_TELEFONO"])

    def test_pu_09_omision_reservas_pasadas(self):
        fecha_pasada = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")
        with self.db._get_connection() as conn:
            conn.execute(
                "INSERT INTO reservas (fecha, hora, personas, nombre, telefono, estado, codigo_confirmacion) VALUES (?, ?, ?, ?, ?, 'confirmada', '9999')",
                (fecha_pasada, "14:00", 2, "Usuario Pasado", "600999999")
            )
            conn.commit()

        res_nombre = self.db.obtener_reservas_por_nombre("Usuario Pasado")
        self.assertEqual(len(res_nombre), 0, "No debe devolver reservas pasadas al buscar por nombre.")

        res_codigo = self.db.obtener_reserva_por_codigo("9999")
        self.assertIsNone(res_codigo, "No debe devolver reservas pasadas al buscar por código.")

if __name__ == "__main__":
    unittest.main()