import os
import sys
import gc
import json
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from alchify.reservations import GestorReservas
from alchify.database.repository import PostgresRepository
from alchify.config import Config

class TestReservasUnitarias:

    @pytest.fixture(autouse=True)
    def _setup(self, repository, db_session, monkeypatch):
        monkeypatch.setattr(Config, "WHATSAPP_ENABLED", False)
        monkeypatch.setattr(Config, "SMS_ENABLED", False)
        monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
        self.session = db_session
        self.db = repository

        # Mock del cliente LLM (None por defecto para usar Regex)
        self.mock_llm_client = None

        # 3. Inicializar gestor inyectando dependencias
        self.gestor = GestorReservas(llm_client=self.mock_llm_client)
        self.gestor.servicio.db = self.db

        self.fecha_abierta = self._obtener_proximo_dia_abierto()

    def _obtener_proximo_dia_abierto(self):
        hoy = datetime.now()
        for i in range(1, 15):
            futuro = hoy + timedelta(days=i)
            if futuro.weekday() not in [0, 1]:
                return futuro.strftime("%d/%m/%Y")
        raise RuntimeError("No se encontró día abierto")

    def test_pu_01_extraccion_directa(self):
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas en la terraza")
        assert self.gestor.datos["fecha"] == self.fecha_abierta
        assert self.gestor.datos["hora"] == "14:00"
        assert self.gestor.datos["personas"] == 2
        assert self.gestor.datos["ubicacion"] == "2"
        assert self.gestor.estado in ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"]

    def test_pu_02_tolerancia_ruido(self):
        self.gestor.procesar_turno("Para 4 personas.")
        assert self.gestor.datos["personas"] == 4
        
        self.gestor.procesar_turno("quiero reservar")
        assert self.gestor.estado == "PIDIENDO_FECHA"
        
        self.gestor.procesar_turno(f"el {self.fecha_abierta}")
        assert self.gestor.estado == "PIDIENDO_HORA"
        
        self.gestor.procesar_turno("mejor a las 21:00")
        assert self.gestor.datos["hora"] == "21:00"
        assert self.gestor.estado == "PIDIENDO_UBICACION"
        
        self.gestor.procesar_turno("en la terraza")
        assert self.gestor.datos["ubicacion"] == "2"
        assert self.gestor.estado in ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"]

    def test_pu_06_huecos_alternativos(self):
        # Llenar todas las mesas a las 14:00 de terraza (capacidad 20)
        fecha_str = self.fecha_abierta + " 14:00"
        fecha_dt = datetime.strptime(fecha_str, "%d/%m/%Y %H:%M")
        from alchify.config import Config
        import zoneinfo
        tz = zoneinfo.ZoneInfo(Config.RESTAURANT_TIMEZONE)
        fecha_dt = fecha_dt.replace(tzinfo=tz)

        self.db.crear_reserva_confirmada(fecha_dt, 20, "Grupo Fake", "600111222", "2")
        
        # Intentar reservar a las 14:00 en terraza para 2
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas en la terraza")

        assert self.gestor.estado == "OFRECIENDO_ALTERNATIVAS"
        assert self.gestor.alternativas

    def test_pu_06_colision_codigo_creacion_devuelve_codigo_persistido(self):
        fecha_dt = datetime.strptime(
            self.fecha_abierta + " 14:00", "%d/%m/%Y %H:%M"
        ).replace(tzinfo=ZoneInfo(Config.RESTAURANT_TIMEZONE))

        primera = self.db.crear_reserva_confirmada(
            fecha_dt, 2, "Codigo Uno", "600111333", "1", "111111"
        )
        segunda = self.db.crear_reserva_confirmada(
            fecha_dt.replace(hour=16), 2, "Codigo Dos", "600111444", "1", "111111"
        )

        assert primera["ok"]
        assert segunda["ok"]
        assert segunda["codigo_confirmacion"] != "111111"
        reserva = self.db.obtener_reserva_por_codigo(segunda["codigo_confirmacion"])
        assert reserva is not None
        assert reserva["nombre"] == "Codigo Dos"

    def test_pu_06_colision_codigo_modificacion_devuelve_codigo_persistido(self):
        fecha_dt = datetime.strptime(
            self.fecha_abierta + " 14:00", "%d/%m/%Y %H:%M"
        ).replace(tzinfo=ZoneInfo(Config.RESTAURANT_TIMEZONE))

        original = self.db.crear_reserva_confirmada(
            fecha_dt, 2, "Modificar Uno", "600111555", "1", "222222"
        )
        ocupante_codigo = self.db.crear_reserva_confirmada(
            fecha_dt.replace(hour=18), 2, "Modificar Dos", "600111666", "1", "333333"
        )
        resultado = self.db.modificar_reserva_confirmada(
            original["reserva_id"],
            self.fecha_abierta,
            "16:00",
            2,
            "333333",
        )

        assert resultado["ok"]
        assert resultado["codigo_confirmacion"] != "333333"
        modificada = self.db.obtener_reserva_por_codigo(resultado["codigo_confirmacion"])
        assert modificada["id"] == original["reserva_id"]
        assert modificada["hora"] == "16:00"
        assert self.db.obtener_reserva_por_codigo(ocupante_codigo["codigo_confirmacion"]) is not None

    def _preparar_reserva_confirmada(self, nombre="Juan", hora="14:00"):
        self.gestor.procesar_turno("quiero reservar")
        self.gestor.procesar_turno(self.fecha_abierta)
        self.gestor.procesar_turno(hora)
        self.gestor.procesar_turno("2")
        self.gestor.procesar_turno("comedor")
        self.gestor.procesar_turno(nombre)
        self.gestor.procesar_turno("600123456")
        self.gestor.procesar_turno("sí, son correctos")
        codigo = getattr(self.gestor, "ultimo_codigo_confirmacion", None)
        return codigo

    def test_pu_07_gestor_usa_codigo_definitivo_tras_colision(self):
        fecha_dt = datetime.strptime(
            self.fecha_abierta + " 18:00", "%d/%m/%Y %H:%M"
        ).replace(tzinfo=ZoneInfo(Config.RESTAURANT_TIMEZONE))
        self.db.crear_reserva_confirmada(
            fecha_dt, 2, "Codigo Existente", "600111777", "1", "444444"
        )

        with patch.object(self.gestor, "_generar_codigo_confirmacion", return_value="444444"):
            codigo = self._preparar_reserva_confirmada(nombre="Codigo Gestor", hora="14:00")

        assert codigo != "444444"
        reserva = self.db.obtener_reserva_por_codigo(codigo)
        assert reserva is not None
        assert reserva["nombre"] == "Codigo Gestor"

    def test_pu_07_cancelacion(self):
        codigo = self._preparar_reserva_confirmada()
        self.gestor.procesar_turno("quiero cancelar")
        assert self.gestor.estado == "PIDIENDO_CODIGO_MC"
        
        self.gestor.procesar_turno(codigo)
        assert self.gestor.estado == "CONFIRMANDO_CANCELACION"
        
        respuesta = self.gestor.procesar_turno("si")
        assert "cancelada" in respuesta.lower()
        assert self.gestor.estado == "INACTIVO"

    def test_pu_07_modificacion(self, monkeypatch):
        codigo = self._preparar_reserva_confirmada(hora="14:00")
        # Today is closed, but the reservation's future day is open.
        now = datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE))
        closed_monday = now - timedelta(days=now.weekday())
        monkeypatch.setattr("alchify.reservations.validators._ahora_restaurante", lambda *_: closed_monday)
        self.gestor.procesar_turno("quiero modificar mi reserva")
        self.gestor.procesar_turno(codigo)
        assert self.gestor.estado == "RECOPILANDO_DATOS_MODIFICACION"
        
        self.gestor.procesar_turno("quiero cambiarlo a las 15:00")
        assert self.gestor.estado == "CONFIRMANDO_MODIFICACION"
        
        respuesta = self.gestor.procesar_turno("sí, confirmo")
        assert "confirmada" in respuesta.lower()

    # PU-08: Context Switching (Interrupción)
    @patch("alchify.reservations.manager.generar_respuesta")
    def test_pu_08_context_switching(self, mock_llm):
        # 1. Pide hora y personas (Usará Regex por defecto)
        self.gestor.procesar_turno(f"Quiero reservar el {self.fecha_abierta} a las 14:00 para 2 personas en comedor")
        assert self.gestor.estado in ["PIDIENDO_NOMBRE", "OFRECIENDO_ALTERNATIVAS"]
        
        self.gestor.llm_client = MagicMock()
        mock_llm.return_value = json.dumps({
            "intencion_reserva": False,
            "fecha": None, "hora": None, "personas": None,
            "ubicacion": None, "nombre": None, "telefono": None
        })
        
        respuesta = self.gestor.procesar_turno("¿Tenéis opciones celíacas?")
        
        assert isinstance(respuesta, dict)
        assert respuesta.get("tipo") == "interrupcion"
        assert respuesta.get("pregunta") == "¿Tenéis opciones celíacas?"
        
        # Verificamos que no ha perdido los datos
        assert self.gestor.datos["hora"] == "14:00"
        assert self.gestor.datos["personas"] == 2
        
        mock_llm.return_value = json.dumps({
            "intencion_reserva": True,
            "fecha": None, "hora": None, "personas": None,
            "ubicacion": None, "nombre": "Pablo", "telefono": None
        })
        self.gestor.procesar_turno("Me llamo Pablo")
        assert self.gestor.datos["nombre"] == "Pablo"
        assert self.gestor.estado in ["PIDIENDO_TELEFONO"]

    def test_pu_09_omision_reservas_pasadas(self):
        fecha_pasada = datetime.now() - timedelta(days=5)
        import zoneinfo
        from alchify.config import Config
        tz = zoneinfo.ZoneInfo(Config.RESTAURANT_TIMEZONE)
        fecha_pasada = fecha_pasada.replace(tzinfo=tz)

        self.db.crear_reserva_confirmada(
            fecha_pasada, 2, "Usuario Pasado", "600999999", "1"
        )

        res_nombre = self.db.obtener_reservas_por_nombre("Usuario Pasado")
        assert len(res_nombre) == 0, "No debe devolver reservas pasadas al buscar por nombre."

        # We need to find the codigo to search for it, as the code is random now.
        from alchify.database.models import Reserva
        reserva = self.session.query(Reserva).filter(Reserva.nombre == "Usuario Pasado").first()
        if reserva:
            res_codigo = self.db.obtener_reserva_por_codigo(reserva.codigo_confirmacion)
            assert res_codigo is None, "No debe devolver reservas pasadas al buscar por código."

    def test_busqueda_combina_telefono_y_nombre_sin_tildes(self):
        fecha_dt = datetime.strptime(
            self.fecha_abierta + " 14:00", "%d/%m/%Y %H:%M"
        ).replace(tzinfo=ZoneInfo(Config.RESTAURANT_TIMEZONE))
        primera = self.db.crear_reserva_confirmada(
            fecha_dt, 2, "José-Luis", "+34 600 321 654", "1"
        )
        self.db.crear_reserva_confirmada(
            fecha_dt.replace(hour=16), 2, "Jose Luis", "600999888", "1"
        )

        por_nombre = self.db.obtener_reservas_por_nombre("JOSE LUIS")
        filtradas = self.db.buscar_reservas_activas(
            nombre="Jose Luis", telefono="600-321-654"
        )

        assert len(por_nombre) == 2
        assert [item["id"] for item in filtradas] == [primera["reserva_id"]]
