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


def test_basic_creation_uses_pending_request_repository_without_availability(monkeypatch):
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


def test_basic_request_listing_allows_operational_default_range():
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


@pytest.mark.parametrize(
    ("channel", "expected_deliveries"),
    [("sms", 1), ("whatsapp", 1), ("none", 0)],
)
def test_basic_api_decision_is_atomic_and_uses_configured_channel(
    db_session, monkeypatch, channel, expected_deliveries,
):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", True)
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", channel)
    request = PostgresRepository().crear_solicitud_pendiente(
        _future_request_time(), 4, "Solicitud basic", "+34 600 100 100", "2",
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
