"""Analítica operativa derivada del historial existente, sin tablas nuevas."""

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from alchify.analytics.service import _change, _time_in_window
from alchify.database.models import Llamada, NotificationEvent, Reserva
from alchify.telephony.server import app


@pytest.fixture
def client(db_session):
    instance = TestClient(app)
    response = instance.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert response.status_code == 200, response.text
    instance.headers.update({"Authorization": f"Bearer {response.json()['access_token']}"})
    return instance


def _seed_current_week(db_session):
    madrid = ZoneInfo("Europe/Madrid")
    local_now = datetime.now(timezone.utc).astimezone(madrid)
    monday = local_now.date() - timedelta(days=local_now.weekday())
    service_local = datetime.combine(monday + timedelta(days=2), time(14, 30), tzinfo=madrid)

    reservation = Reserva(
        restaurant_id="alchi-burger",
        ubicacion_id="1",
        inicio=service_local.astimezone(timezone.utc),
        fin=(service_local + timedelta(hours=1)).astimezone(timezone.utc),
        personas=6,
        nombre="Analítica Test",
        telefono="600111222",
        telefono_normalizado="600111222",
        estado="confirmada",
        origen="voz",
        codigo_confirmacion="ANA001",
    )
    db_session.add(reservation)
    db_session.flush()

    started = datetime.now(timezone.utc) - timedelta(minutes=3)
    phone_call = Llamada(
        restaurant_id="alchi-burger",
        reserva_id=reservation.id,
        telefono="600111222",
        iniciada_en=started,
        finalizada_en=started + timedelta(seconds=120),
        estado="completada",
        codigo_reserva="ANA001",
        numero_turnos=4,
    )
    db_session.add(phone_call)
    db_session.flush()

    db_session.add(NotificationEvent(
        restaurant_id="alchi-burger",
        reservation_id=reservation.id,
        source_call_id=phone_call.id,
        event_type="alta",
        origin="voz",
        snapshot={
            "reserva_id": reservation.id,
            "nombre": reservation.nombre,
            "telefono": reservation.telefono,
            "fecha": service_local.strftime("%Y-%m-%d"),
            "hora": "14:30",
            "personas": 6,
            "ubicacion_id": "1",
            "mesa_pks": [],
            "capacidad_asignada": 0,
            "estado": "confirmada",
        },
        dedup_key="analytics:test:alta",
        created_at=datetime.now(timezone.utc),
    ))
    db_session.commit()


def test_analitica_resume_actividad_servicio_y_llamadas(client, db_session):
    _seed_current_week(db_session)
    response = client.get("/api/v1/analitica", params={"periodo": "semana"})
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["periodo"] == "semana"
    assert body["timezone"] == "Europe/Madrid"
    assert body["actividad"]["reservas_recibidas"] == 1
    assert body["actividad"]["personas_recibidas"] == 6
    assert body["actividad"]["reservas_alchify"] == 1
    assert body["actividad"]["canales"] == [{"origen": "voz", "reservas": 1, "personas": 6}]
    assert body["servicio"]["reservas_programadas"] == 1
    assert body["servicio"]["personas_programadas"] == 6
    assert body["servicio"]["hora_punta"]["hora"] == "14:30"
    assert body["servicio"]["zonas"][0]["nombre"] == "Comedor"
    assert body["llamadas"]["total"] == 1
    assert body["llamadas"]["reservas_creadas"] == 1
    assert body["llamadas"]["conversion_reserva"] == 100.0
    assert body["llamadas"]["duracion_media_segundos"] == 120.0


def test_analitica_rechaza_periodos_futuros(client):
    response = client.get("/api/v1/analitica", params={"periodo": "mes", "offset": 1})
    assert response.status_code == 422


def test_ocupacion_manual_no_infla_metricas_de_reservas(client, db_session):
    _seed_current_week(db_session)
    response = client.post('/api/v1/reservas/ocupacion', json={'ubicacion_id': '1', 'mesa_pks': [1, 2]})
    assert response.status_code == 201, response.text
    summary = client.get('/api/v1/analitica', params={'periodo': 'semana'})
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body['actividad']['reservas_recibidas'] == 1
    assert body['actividad']['personas_recibidas'] == 6
    assert body['servicio']['reservas_programadas'] == 1
    assert body['servicio']['personas_programadas'] == 6


def test_comparacion_no_inventa_porcentaje_sin_base_previa():
    assert _change(4, 0) is None
    assert _change(12, 10) == 20.0


def test_horario_soporta_tramos_que_cruzan_medianoche():
    assert _time_in_window(time(23, 30), time(19, 0), time(2, 0)) is True
    assert _time_in_window(time(1, 30), time(19, 0), time(2, 0)) is True
    assert _time_in_window(time(12, 0), time(19, 0), time(2, 0)) is False
