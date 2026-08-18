"""Pruebas de integración de la API V1 contra PostgreSQL real."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from alchify.database.models import Mesa
from alchify.telephony.server import app
from restaurant.schedule import RestaurantSchedule, load_schedule


@pytest.fixture
def client(db_session):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert response.status_code == 200, response.text
    client.headers.update({"Authorization": f"Bearer {response.json()['access_token']}"})
    return client


def _fecha_hora_abierta() -> tuple[str, str]:
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    horario = load_schedule()
    for offset in range(2, 30):
        candidata = (ahora + timedelta(days=offset)).date()
        if candidata.weekday() in horario.closed_weekdays:
            continue
        return candidata.isoformat(), horario.kitchen_periods[-1][0]
    raise AssertionError("No se encontró un día abierto de prueba")


def test_openapi_mantiene_health_y_webhooks_fuera_de_api(client):
    paths = app.openapi()["paths"]

    assert "/api/v1/reservas" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/disponibilidad" in paths
    assert "/api/v1/ubicaciones" in paths
    assert "/api/v1/mesas" in paths
    assert "/health/live" in paths
    assert "/health/ready" in paths
    assert "/voice" in paths
    assert "/whatsapp/reply" in paths
    assert client.get("/health/live").json() == {"status": "ok"}


def test_api_crud_es_atomico_idempotente_y_no_notifica(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    payload = {
        "fecha": fecha,
        "hora": hora,
        "personas": 2,
        "nombre": "Panel API",
        "telefono": "+34 600 100 200",
        "ubicacion_id": "1",
    }

    rechazado = client.post("/api/v1/reservas", json={**payload, "notificar": True})
    assert rechazado.status_code == 400
    assert set(rechazado.json()) == {"code", "message", "details"}

    creada = client.post("/api/v1/reservas", json=payload)
    assert creada.status_code == 201, creada.text
    detalle = creada.json()
    reserva_id = detalle["id"]
    assert detalle["ubicacion"]["id"] == "1"
    assert detalle["mesas"]
    assert detalle["inicio"].endswith(("Z", "+00:00"))
    assert detalle["fecha_local"] == fecha

    listado = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "q": "Panel API"},
    )
    assert listado.status_code == 200, listado.text
    assert [item["id"] for item in listado.json()["items"]] == [reserva_id]

    modificada = client.patch(
        f"/api/v1/reservas/{reserva_id}",
        json={"personas": 3},
    )
    assert modificada.status_code == 200, modificada.text
    assert modificada.json()["personas"] == 3
    assert modificada.json()["codigo_confirmacion"] == detalle["codigo_confirmacion"]

    cancelada = client.post(f"/api/v1/reservas/{reserva_id}/cancelacion")
    assert cancelada.status_code == 200, cancelada.text
    assert cancelada.json()["estado"] == "cancelada"

    segunda_cancelacion = client.post(f"/api/v1/reservas/{reserva_id}/cancelacion")
    assert segunda_cancelacion.status_code == 200, segunda_cancelacion.text
    assert segunda_cancelacion.json()["estado"] == "cancelada"


def test_listado_usa_cursor_estable(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    for indice in range(2):
        response = client.post(
            "/api/v1/reservas",
            json={
                "fecha": fecha,
                "hora": hora,
                "personas": 2,
                "nombre": f"Cursor {indice}",
                "telefono": f"+34 600 100 2{indice:02d}",
                "ubicacion_id": "1",
            },
        )
        assert response.status_code == 201, response.text

    primera = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "limit": 1},
    )
    assert primera.status_code == 200, primera.text
    datos = primera.json()
    assert len(datos["items"]) == 1
    assert datos["next_cursor"]

    segunda = client.get(
        "/api/v1/reservas",
        params={"desde": fecha, "hasta": fecha, "limit": 1, "cursor": datos["next_cursor"]},
    )
    assert segunda.status_code == 200, segunda.text
    assert len(segunda.json()["items"]) == 1
    assert segunda.json()["items"][0]["id"] != datos["items"][0]["id"]


def test_disponibilidad_respeta_ubicacion_y_validacion(client, db_session):
    fecha, hora = _fecha_hora_abierta()
    comedor = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "1"},
    )
    assert comedor.status_code == 200, comedor.text
    assert comedor.json()["disponible"] is True
    assert all(mesa["id"] <= 10 for mesa in comedor.json()["mesas"])

    terraza = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "2"},
    )
    assert terraza.status_code == 200, terraza.text
    assert terraza.json()["ubicacion"]["id"] == "2"
    assert all(mesa["id"] >= 11 for mesa in terraza.json()["mesas"])

    inexistente = client.get(
        "/api/v1/disponibilidad",
        params={"fecha": fecha, "hora": hora, "personas": 2, "ubicacion_id": "99"},
    )
    assert inexistente.status_code == 404
    assert inexistente.json()["code"] == "ubicacion_no_encontrada"


def test_api_rechaza_hora_pasada_del_dia_actual(client, db_session, monkeypatch):
    # El día actual del entorno puede ser un día de cierre; para probar
    # específicamente la comparación de hora, se mantiene el horario real y
    # se abre sólo el conjunto de días de la fixture.
    horario = load_schedule()
    monkeypatch.setattr(
        "alchify.reservations.validators.load_schedule",
        lambda: RestaurantSchedule(frozenset(), horario.kitchen_periods),
    )
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    response = client.post(
        "/api/v1/reservas",
        json={
            "fecha": ahora.date().isoformat(),
            "hora": ahora.strftime("%H:%M"),
            "personas": 2,
            "nombre": "Hora pasada",
            "telefono": "+34 600 100 299",
            "ubicacion_id": "1",
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "fecha_hora_pasada"


def test_alta_concurrente_http_devuelve_un_409(client, db_session):
    # Dejar una única mesa de dos plazas para forzar la carrera sobre la
    # restricción EXCLUDE real de PostgreSQL.
    db_session.execute(
        update(Mesa)
        .where(Mesa.ubicacion_id == "1", Mesa.id != 6)
        .values(activa=False)
    )
    db_session.commit()
    fecha, hora = _fecha_hora_abierta()
    payload_base = {
        "fecha": fecha,
        "hora": hora,
        "personas": 2,
        "telefono": "+34 600 100 298",
        "ubicacion_id": "1",
    }
    authorization = client.headers["Authorization"]

    def alta(indice: int):
        thread_client = TestClient(app)
        try:
            return thread_client.post(
                "/api/v1/reservas",
                json={**payload_base, "nombre": f"Carrera {indice}"},
                headers={"Authorization": authorization},
            )
        finally:
            thread_client.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(alta, (1, 2)))

    assert sorted(response.status_code for response in responses) == [201, 409]
    assert sum(response.json().get("code") == "sin_disponibilidad" for response in responses) == 1
