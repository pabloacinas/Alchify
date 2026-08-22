import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest
from sqlalchemy import delete, select

from fastapi.testclient import TestClient

from alchify.database.engine import get_db_session
from alchify.database.models import Mesa, Reserva
from alchify.reservations import GestorReservas
from alchify.reservations.service import ServicioReservasReal
from alchify.llm.client import obtener_cliente
from alchify.telephony.server import app
import alchify.telephony.server as telefonia_server

from alchify.config import Config
HAS_GEMINI = bool(Config.GCP_PROJECT_ID)
RUN_EXTERNAL_TESTS = os.getenv("RUN_EXTERNAL_TESTS") == "1"

class TestIntegracion:
    @pytest.fixture(autouse=True)
    def _setup(self, repository, db_session, monkeypatch):
        self.db = repository
        db_session.execute(delete(Mesa))
        db_session.add_all(
            [
                Mesa(capacidad=2, ubicacion_id="1"),
                Mesa(capacidad=2, ubicacion_id="1"),
                Mesa(capacidad=4, ubicacion_id="1"),
                Mesa(capacidad=4, ubicacion_id="1"),
                Mesa(capacidad=6, ubicacion_id="1"),
            ]
        )
        db_session.commit()

        self.client = TestClient(app)
        self.mock_whatsapp_directo = MagicMock()
        self.mock_comprobante = MagicMock()
        self.mock_cancelacion = MagicMock()
        monkeypatch.setattr(telefonia_server, "DB_WHATSAPP", ServicioReservasReal(repository))
        monkeypatch.setattr(telefonia_server, "whatsapp_enviar_directo", self.mock_whatsapp_directo)
        monkeypatch.setattr(telefonia_server, "enviar_comprobante_reserva_async", self.mock_comprobante)
        monkeypatch.setattr(telefonia_server, "enviar_cancelacion_async", self.mock_cancelacion)
        self.llm_client = MagicMock()
        self.gestor = GestorReservas(llm_client=self.llm_client)
        self.gestor.servicio.db = repository
        self.fecha_abierta = self._obtener_proximo_dia_abierto()

    def _obtener_proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró día abierto")
        
    def _forzar_reserva_confirmada(self, telefono="whatsapp:+34600111222"):
        fecha_iso = self.gestor.servicio.normalizar_fecha(self.fecha_abierta)
        codigo = "123456"
        res = self.db.crear_reserva_confirmada(
            fecha_iso,
            "14:00",
            2,
            "TestUser",
            telefono,
            codigo,
            ubicacion_id="1",
        )
        assert res["ok"], res
        assert res["reserva_id"] is not None, res
        return res["reserva_id"]

    def _get_reserva(self, reserva_id):
        with get_db_session() as session:
            row = session.execute(select(Reserva).where(Reserva.id == reserva_id)).scalar_one_or_none()
            if row is None:
                return None
            return {
                "id": row.id,
                "estado": row.estado,
                "codigo_confirmacion": row.codigo_confirmacion,
                "nombre": row.nombre,
                "personas": row.personas,
            }

    # ==========================
    # LLM INTEGRATION TESTS
    # ==========================
    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_01_reserva_limpia(self):
        respuesta = self.gestor.procesar_turno(f"Hola, buenas. Quería reservar una mesa para cenar el {self.fecha_abierta} a las 21:00. Somos 4 personas, me llamo Carlos y mi teléfono es el 600123456.")
        
        # Enviar confirmación manual si el LLM extrajo bien pero el sistema pide validar
        if self.gestor.estado in ["CONFIRMANDO_CREACION", "CONFIRMANDO_DATOS"]:
            self.gestor.procesar_turno("sí, confirma")

        reservas = self.db.obtener_reservas_por_nombre("Carlos")

        assert len(reservas) >= 1
        reserva = reservas[-1]
        assert reserva["estado"] == "confirmada"
        assert "CARLOS" in reserva["nombre"].upper()
        assert reserva["personas"] == 4

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_02_cancelacion_llm(self):
        res_id = self._forzar_reserva_confirmada("600111222")
        reserva = self._get_reserva(res_id)
        
        self.gestor.procesar_turno("Tengo un imprevisto, quiero cancelar mi reserva.")
        assert self.gestor.estado == "PIDIENDO_CODIGO_MC"
        self.gestor.procesar_turno(f"Es la {reserva['codigo_confirmacion']}")
        self.gestor.procesar_turno("Sí, cancela")
        
        r_db = self._get_reserva(res_id)
        assert r_db["estado"] == "cancelada"

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_03_modificacion_llm(self):
        res_id = self._forzar_reserva_confirmada("600111222")
        reserva = self._get_reserva(res_id)
        
        self.gestor.procesar_turno("Quiero modificar mi reserva")
        assert self.gestor.estado == "PIDIENDO_CODIGO_MC"
        
        self.gestor.procesar_turno(reserva["codigo_confirmacion"])
        assert self.gestor.estado == "RECOPILANDO_DATOS_MODIFICACION"
        
        self.gestor.procesar_turno("finalmente seremos 4 personas")
        assert self.gestor.estado == "CONFIRMANDO_MODIFICACION"
        
        self.gestor.procesar_turno("sí, confirmo")
        
        r_db = self._get_reserva(res_id)
        assert r_db["personas"] == 4
        assert r_db["estado"] == "confirmada"

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_04_context_switching_rag(self):
        self.gestor.procesar_turno(f"Quería reservar el {self.fecha_abierta}")
        respuesta = self.gestor.procesar_turno("Oye, ¿hacéis menú degustación?")
        
        assert isinstance(respuesta, dict)
        assert respuesta.get("tipo") == "interrupcion"
        
        # Mantiene la fecha
        assert self.gestor.datos["fecha"] == self.fecha_abierta

    @unittest.skipUnless(HAS_GEMINI and RUN_EXTERNAL_TESTS, "Prueba externa: define RUN_EXTERNAL_TESTS=1 y configura Gemini")
    def test_int_09_alucinacion_llm(self):
        self.gestor.procesar_turno("Quiero reservar 5 billones de mesas en Júpiter para ayer a las 38:00")
        assert self.gestor.estado in ["PIDIENDO_FECHA", "PIDIENDO_HORA", "PIDIENDO_PERSONAS", "INACTIVO"]

    # ==========================
    # WEBHOOK FASTAPI TESTS
    # ==========================
    def test_int_05_webhook_texto_generico_con_reserva_activa(self):
        reserva_id = self._forzar_reserva_confirmada("whatsapp:+34600111222")
        assert self._get_reserva(reserva_id) is not None

        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34600111222",
            "Body": "hola qué tal"
        })
        assert response.status_code == 200
        
        res_db = self._get_reserva(reserva_id)
        assert res_db["estado"] == "confirmada"
        args = self.mock_whatsapp_directo.call_args[0]
        assert "Tu reserva ya está confirmada" in args[1]

    def test_int_06_webhook_cancelar(self):
        # La reserva se guarda con el número que facilita el cliente, mientras
        # Twilio entrega las respuestas como "whatsapp:+34...".
        reserva_id = self._forzar_reserva_confirmada("600111222")
        reserva = self._get_reserva(reserva_id)

        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34600111222",
            "Body": f"CANCELAR {reserva['codigo_confirmacion']}"
        })
        assert response.status_code == 200
        
        res_db = self._get_reserva(reserva_id)
        assert res_db["estado"] == "cancelada"
        self.mock_cancelacion.assert_called_once()

    def test_int_06b_webhook_cancelar_sin_codigo_pide_codigo(self):
        reserva_id = self._forzar_reserva_confirmada("whatsapp:+34600111222")

        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34600111222",
            "Body": "CANCELAR"
        })
        assert response.status_code == 200

        res_db = self._get_reserva(reserva_id)
        assert res_db["estado"] == "confirmada"
        self.mock_cancelacion.assert_not_called()
        args = self.mock_whatsapp_directo.call_args[0]
        assert "código de confirmación" in args[1]

    def test_int_07_webhook_desconocido(self):
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34999999999",
            "Body": "CANCELAR AB1234"
        })
        assert response.status_code == 200
        self.mock_whatsapp_directo.assert_called_with(
            "whatsapp:+34999999999",
            "No hemos encontrado ninguna reserva confirmada con ese código para este número de teléfono.",
        )

    def test_int_08_webhook_basura(self):
        response = self.client.post("/whatsapp/reply", data={
            "From": "whatsapp:+34999999999",
            "Body": "jajajaja patatas"
        })
        assert response.status_code == 200
        
        args = self.mock_whatsapp_directo.call_args[0]
        assert "No hemos entendido tu mensaje" in args[1]
