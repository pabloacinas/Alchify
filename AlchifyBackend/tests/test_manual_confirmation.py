from unittest.mock import Mock
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from alchify.config import Config
from alchify.database.models import MessageDelivery, NotificationEvent, ReservaMesa
from alchify.database.repository import PostgresRepository
from alchify.reservations.domain import ReservationDomainError
from alchify.reservations.management_service import ManagementService
from alchify.reservations.service import ServicioReservasReal
from alchify.restaurant.runtime import get_restaurant_config
from alchify.telephony.server import app


@pytest.mark.parametrize("mode", ["complete"])
def test_runtime_accepts_implemented_modes(monkeypatch, mode):
    monkeypatch.setattr(Config, "APP_ENV", "development")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", mode)

    Config.validate_runtime()


def test_runtime_accepts_integrated_covermanager_mock_in_development(monkeypatch):
    monkeypatch.setattr(Config, "APP_ENV", "development")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    monkeypatch.setattr(Config, "INTEGRATED_PROVIDER", "covermanager")
    monkeypatch.setattr(Config, "COVERMANAGER_TRANSPORT", "mock")
    monkeypatch.setattr(Config, "COVERMANAGER_RESTAURANT_SLUG", "test-restaurant")

    Config.validate_runtime()


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        ("basic", "debe ser 'complete' o 'integrated'"),
        ("unknown", "debe ser 'complete' o 'integrated'"),
    ],
)
def test_runtime_rejects_unavailable_or_unknown_modes(monkeypatch, mode, message):
    monkeypatch.setattr(Config, "APP_ENV", "development")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", mode)

    with pytest.raises(RuntimeError, match=message):
        Config.validate_runtime()


def test_runtime_rejects_incomplete_or_unsafe_integrated_config(monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    monkeypatch.setattr(Config, "INTEGRATED_PROVIDER", "")
    with pytest.raises(RuntimeError, match="INTEGRATED_PROVIDER"):
        Config.validate_runtime()

    monkeypatch.setattr(Config, "INTEGRATED_PROVIDER", "covermanager")
    monkeypatch.setattr(Config, "COVERMANAGER_TRANSPORT", "")
    with pytest.raises(RuntimeError, match="COVERMANAGER_TRANSPORT"):
        Config.validate_runtime()

    monkeypatch.setattr(Config, "COVERMANAGER_TRANSPORT", "mock")
    monkeypatch.setattr(Config, "COVERMANAGER_RESTAURANT_SLUG", "test-restaurant")
    monkeypatch.setattr(Config, "APP_ENV", "production")
    with pytest.raises(RuntimeError, match="mock no está permitido"):
        Config.validate_runtime()


def test_manual_confirmation_uses_pending_request_repository_without_availability(monkeypatch):
    repository = Mock()
    repository.crear_solicitud_pendiente.return_value = {
        "ok": True,
        "pendiente": True,
        "estado": "pendiente",
        "reserva_id": 42,
        "mesa_pks": [],
    }
    service = ServicioReservasReal(repository)
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", True)
    monkeypatch.setattr(service, "_despachar_notificaciones", Mock())

    result = service.crear_reserva_confirmada(
        "2030-08-30", "14:00", 6, "Ana", "600123456", ubicacion_id="1",
        origen="whatsapp",
    )

    assert result["estado"] == "pendiente"
    assert result["mesa_pks"] == []
    repository.crear_solicitud_pendiente.assert_called_once()
    repository.crear_reserva_confirmada.assert_not_called()
    repository.encontrar_combinacion_mesas_disponibles.assert_not_called()


def test_complete_provider_keeps_local_signatures_for_confirmed_proposals(monkeypatch):
    class StrictRepository:
        def crear_reserva_confirmada(self, fecha, hora, personas, nombre, telefono, codigo, *, origen):
            return {"ok": True, "codigo_confirmacion": codigo}

        def cancelar_reserva(self, reserva_id, *, origen, version_esperada):
            return "cancelada"

        def modificar_reserva_confirmada(
            self, reserva_id, fecha, hora, personas, codigo, *,
            nueva_ubicacion, origen, version_esperada,
        ):
            return {"ok": True, "codigo_confirmacion": codigo}

    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    service = ServicioReservasReal(StrictRepository())
    monkeypatch.setattr(service, "_despachar_notificaciones", Mock())

    assert service.crear_reserva_confirmada(
        "2030-08-30", "14:00", 2, "Ana", "600123456", "123456",
        origen="voz", operation_key="proposal-create",
    )["ok"]
    assert service.modificar_reserva_confirmada(
        1, "2030-08-31", "14:30", 2, "654321",
        nueva_ubicacion="1", origen="voz", version_esperada="old",
        operation_key="proposal-update",
    )["ok"]
    assert service.cancelar_reserva(
        1, origen="voz", version_esperada="old", operation_key="proposal-cancel"
    ) == "cancelada"


def test_complete_creation_keeps_existing_repository_path(monkeypatch):
    repository = Mock()
    repository.crear_reserva_confirmada.return_value = {"ok": True, "reserva_id": 7}
    service = ServicioReservasReal(repository)
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(service, "_despachar_notificaciones", Mock())

    service.crear_reserva_confirmada(
        "2030-08-30", "14:00", 2, "Luis", "600123456", ubicacion_id="1",
        origen="voz",
    )

    repository.crear_reserva_confirmada.assert_called_once()
    repository.crear_solicitud_pendiente.assert_not_called()


def test_manual_request_listing_allows_operational_default_range():
    repository = Mock()
    repository.listar_reservas.return_value = {"items": [], "next_cursor": None}
    service = ServicioReservasReal(repository)
    management = ManagementService(service)

    response = management.listar_solicitudes(
        desde=None, hasta=None, estado=None, query=None, limit=100, cursor=None,
    )

    assert response == {"items": [], "next_cursor": None}
    assert repository.listar_reservas.call_args.kwargs["confirmacion_manual"] is True


def test_second_decision_is_exposed_as_conflict():
    repository = Mock()
    repository.decidir_solicitud.return_value = {
        "ok": False,
        "reason": "decision_ya_realizada",
    }
    start = _future_request_time()
    repository.obtener_reserva_por_id.return_value = {
        "confirmacion_manual": True, "personas": 2,
        "fecha_local": start.strftime("%Y-%m-%d"), "hora_local": start.strftime("%H:%M"),
        "actualizado_en": start,
    }
    management = ManagementService(ServicioReservasReal(repository))

    with pytest.raises(ReservationDomainError) as captured:
        management.decidir_solicitud(9, aceptar=True, user_id=3)

    assert captured.value.code == "decision_ya_realizada"


def _future_request_time():
    now = datetime.now(ZoneInfo(get_restaurant_config().timezone))
    open_days = {
        period.weekday
        for period in get_restaurant_config().schedule_periods
        if period.period_type == "kitchen"
    }
    for offset in range(2, 30):
        day = (now + timedelta(days=offset)).date()
        if day.weekday() in open_days:
            return datetime.combine(day, datetime.strptime("20:30", "%H:%M").time(), tzinfo=now.tzinfo)
    raise AssertionError("No se encontró un día abierto para la prueba")


def _request_client():
    client = TestClient(app)
    login = client.post('/api/v1/auth/login', json={
        'username': 'alchiburger', 'password': 'alchiburger', 'client_type': 'web',
    })
    assert login.status_code == 200, login.text
    client.headers.update({'Authorization': f"Bearer {login.json()['access_token']}"})
    return client


def _request_form(start, **changes):
    return {
        'fecha': start.strftime('%Y-%m-%d'), 'hora': start.strftime('%H:%M'),
        'personas': 4, 'nombre': 'Ana editada', 'telefono': '600123456',
        'ubicacion_id': '1', 'observaciones': 'Trona',
        'modo_asignacion': 'automatica', 'mesa_pks': [], 'notificar': False,
        **changes,
    }


@pytest.mark.parametrize('mode', ['automatica', 'manual'])
def test_request_accepts_normal_reservation_form_and_assignment(db_session, monkeypatch, mode):
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'none')
    repository = PostgresRepository()
    start = _future_request_time()
    request_id = repository.crear_solicitud_pendiente(start, 2, 'Ana', '600123456', '2')['reserva_id']
    table = next(item for item in repository.listar_mesas() if item['ubicacion_id'] == '1')
    form = _request_form(start, modo_asignacion=mode, mesa_pks=[table['pk']] if mode == 'manual' else [])
    response = _request_client().post(f'/api/v1/solicitudes/{request_id}/aceptacion', json={'reserva': form})
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail['id'] == request_id
    assert detail['estado'] == 'confirmada'
    assert detail['modo_asignacion'] == mode
    assert detail['nombre'] == 'Ana editada'
    assert detail['personas'] == 4
    assert detail['observaciones'] == 'Trona'
    assert detail['ubicacion']['id'] == '1'
    assert detail['mesas']
    if mode == 'manual':
        assert [item['pk'] for item in detail['mesas']] == [table['pk']]


def test_manual_request_conflict_keeps_original_draft_and_decision(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'none')
    repository = PostgresRepository()
    start = _future_request_time()
    table = next(item for item in repository.listar_mesas() if item['ubicacion_id'] == '1')
    occupied = repository.crear_reserva_confirmada(start, 2, 'Otra reserva', '600123456', '1',
        modo_asignacion='manual', mesa_pks=[table['pk']])
    assert occupied['ok']
    request_id = repository.crear_solicitud_pendiente(start, 2, 'Ana', '600123456', '2')['reserva_id']
    client = _request_client()
    response = client.post(f'/api/v1/solicitudes/{request_id}/aceptacion', json={
        'reserva': _request_form(start, modo_asignacion='manual', mesa_pks=[table['pk']]),
    })
    assert response.status_code == 409, response.text
    detail = client.get(f'/api/v1/reservas/{request_id}').json()
    assert detail['estado'] == 'pendiente'
    assert detail['nombre'] == 'Ana'
    assert detail['ubicacion']['id'] == '2'
    assert detail['observaciones'] is None
    assert detail['mesas'] == []
    assert detail['decidida_en'] is None


def test_request_rejection_saves_reason_without_assignment(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'none')
    repository = PostgresRepository()
    request_id = repository.crear_solicitud_pendiente(_future_request_time(), 2, 'Ana', '600123456', '1')['reserva_id']
    response = _request_client().post(f'/api/v1/solicitudes/{request_id}/rechazo', json={'motivo': 'Aforo completo'})
    assert response.status_code == 200, response.text
    assert response.json()['estado'] == 'cancelada'
    assert response.json()['motivo_decision'] == 'Aforo completo'
    assert response.json()['nombre'] == 'Ana'
    assert response.json()['mesas'] == []


def test_request_manual_assignment_uses_normal_payload_validation(db_session):
    repository = PostgresRepository()
    start = _future_request_time()
    request_id = repository.crear_solicitud_pendiente(start, 2, 'Ana', '600123456', '1')['reserva_id']
    response = _request_client().post(f'/api/v1/solicitudes/{request_id}/aceptacion', json={
        'reserva': _request_form(start, modo_asignacion='manual'),
    })
    assert response.status_code == 422, response.text
    assert repository.obtener_reserva_por_id(request_id)['estado'] == 'pendiente'


@pytest.mark.parametrize(
    ("channel", "expected_deliveries"),
    [("sms", 1), ("whatsapp", 1), ("none", 0)],
)
def test_manual_api_decision_is_atomic_and_uses_configured_channel(
    db_session, monkeypatch, channel, expected_deliveries,
):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", True)
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", channel)
    request = PostgresRepository().crear_solicitud_pendiente(
        _future_request_time(), 4, "Solicitud manual", "+34 600 100 100", "2",
        origen="whatsapp",
    )
    request_id = request["reserva_id"]
    assert request["estado"] == "pendiente"
    assert request["mesa_pks"] == []
    assert db_session.scalar(select(func.count()).select_from(ReservaMesa)) == 0
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 1

    client = TestClient(app)
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["service_mode"] == "complete"
    assert login.json()["user"]["capabilities"]["requests"] is True
    client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})

    assert client.get("/api/v1/reservas").status_code == 200
    assert client.get("/api/v1/disponibilidad", params={
        "fecha": _future_request_time().strftime("%Y-%m-%d"), "hora": _future_request_time().strftime("%H:%M"), "personas": 2, "ubicacion_id": "2",
    }).status_code == 200
    listing = client.get("/api/v1/solicitudes")
    assert listing.status_code == 200, listing.text
    assert [item["id"] for item in listing.json()["items"]] == [request_id]

    accepted = client.post(f"/api/v1/solicitudes/{request_id}/aceptacion")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["estado"] == "confirmada"
    # La aceptación asigna mesas en la misma reserva.
    assert accepted.json()["mesas"]
    assert accepted.json()["aviso_cliente"]["canal"] == (channel if expected_deliveries else None)
    assert client.post(f"/api/v1/solicitudes/{request_id}/rechazo").status_code == 409
    assert db_session.scalar(select(func.count()).select_from(ReservaMesa)) > 0
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == expected_deliveries
