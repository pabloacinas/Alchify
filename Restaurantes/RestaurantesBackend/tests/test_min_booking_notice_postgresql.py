"""Escenarios de restaurante con inventario, transacciones y locks PostgreSQL reales."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select, update

from alchify.config import Config
from alchify.telephony.history import ConversationAuditService
from alchify.database.engine import get_db_session
from alchify.database.models import Mesa, MessageDelivery, NotificationEvent, Reserva, ReservaMesa
from alchify.database.repository import PostgresRepository
from alchify.reservations.service import ServicioReservasReal
from alchify.restaurant.runtime import configure_restaurant, get_restaurant_config


START_CALL_HISTORY = ConversationAuditService.iniciar_llamada

DATE = "2030-10-06"
ZONE = ZoneInfo("Europe/Madrid")


@pytest.fixture
def restaurant(db_session, repository, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 60)
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "none")
    db_session.execute(update(Mesa).values(activa=False))
    db_session.execute(update(Mesa).where(Mesa.id.in_([1, 11])).values(activa=True, capacidad=2))
    db_session.commit()
    clock = [datetime(2030, 10, 6, 14, tzinfo=ZONE)]
    service = ServicioReservasReal(repository, clock=lambda: clock[0])
    service._despachar_notificaciones = Mock()
    return SimpleNamespace(service=service, repo=repository, clock=clock, session=db_session)


def counts():
    with get_db_session() as session:
        return tuple(session.scalar(select(func.count()).select_from(model))
                     for model in (Reserva, ReservaMesa, NotificationEvent, MessageDelivery))


def create(restaurant, hour="15:00", *, origin="voz", zone="1", people=2, code=None):
    return restaurant.service.crear_reserva_confirmada(
        DATE, hour, people, "Cliente Prueba", "600111222", code,
        ubicacion_id=zone, origen=origin,
    )


@pytest.mark.parametrize("channel", ["voz", "whatsapp", "asistente_textual"])
def test_blocked_create_has_no_persisted_reservation_assignment_or_receipt(restaurant, channel):
    before = counts()
    for _ in range(3):
        result = create(restaurant, "14:30", origin=channel)
        assert result["reason"] == "antelacion_insuficiente"
    assert counts() == before == (0, 0, 0, 0)
    restaurant.service._despachar_notificaciones.assert_not_called()


def test_exact_boundary_and_later_are_saved_with_normal_duration(restaurant):
    assert create(restaurant)["ok"]
    assert create(restaurant, "15:30", zone="2")["ok"]
    with get_db_session() as session:
        reservations = session.scalars(select(Reserva).order_by(Reserva.id)).all()
        assert len(reservations) == 2
        assert all(row.fin - row.inicio == timedelta(minutes=60) for row in reservations)
        assert all(row.estado == "confirmada" for row in reservations)


def test_busy_dining_room_does_not_offer_free_terrace_by_accident(restaurant):
    assert create(restaurant, "14:30", origin="aplicacion")["ok"]
    dining = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 2, ubicacion_id="1")
    terrace = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 2, ubicacion_id="2")
    assert dining["alternatives"] == ["15:30"]
    assert terrace["alternatives"] == ["15:00", "15:30"]


def test_long_meal_respects_configured_duration_and_does_not_invent_tables(restaurant):
    configure_restaurant(replace(get_restaurant_config(), reservation_duration_minutes=150))
    assert create(restaurant, "13:30", origin="aplicacion")["ok"]
    result = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 2, ubicacion_id="1")
    assert result["reason"] == "antelacion_insuficiente"
    assert result["alternatives"] == []  # Mesa ocupada hasta las 16:00; cocina cierra a las 15:30.
    with get_db_session() as session:
        row = session.scalars(select(Reserva)).one()
        assert row.fin - row.inicio == timedelta(minutes=150)


def test_party_needs_existing_table_combination_even_after_notice_passes(restaurant):
    result = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 4, ubicacion_id="1")
    assert result["alternatives"] == []
    restaurant.session.execute(update(Mesa).where(Mesa.id == 2).values(activa=True, capacidad=2))
    restaurant.session.commit()
    result = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 4, ubicacion_id="1")
    assert result["alternatives"] == ["15:00", "15:30"]
    confirmed = create(restaurant, people=4)
    assert confirmed["ok"]
    assert set(confirmed["mesa_pks"]) == {1, 2}


def test_last_table_taken_after_offer_is_never_double_booked(restaurant):
    availability = restaurant.service.consultar_disponibilidad_reservas(DATE, "14:30", 2, ubicacion_id="1")
    assert "15:00" in availability["alternatives"]
    assert create(restaurant, origin="aplicacion")["ok"]
    late_customer = create(restaurant)
    assert not late_customer["ok"]
    assert late_customer["reason"] in {"sin_disponibilidad", "conflicto_concurrencia"}
    assert counts()[:3] == (1, 1, 1)


@pytest.mark.parametrize("round_no", range(3))
def test_twelve_concurrent_customers_mix_blocked_and_last_table_requests(restaurant, round_no):
    def attempt(index):
        service = ServicioReservasReal(PostgresRepository(), clock=lambda: restaurant.clock[0])
        service._despachar_notificaciones = Mock()
        return service.crear_reserva_confirmada(
            DATE, "14:30" if index < 6 else "15:00", 2, f"Cliente {round_no}-{index}",
            "600111222", ubicacion_id="1", origen="voz" if index % 2 else "whatsapp",
        )
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, range(12)))
    assert all(row["reason"] == "antelacion_insuficiente" for row in results[:6])
    assert sum(bool(row.get("ok")) for row in results) == 1
    assert counts()[:3] == (1, 1, 1)
    with get_db_session() as session:
        row = session.scalars(select(Reserva)).one()
        assert row.inicio.astimezone(ZONE).strftime("%H:%M") == "15:00"


@pytest.mark.parametrize("operation", ["create", "modify"])
def test_real_table_lock_wait_cannot_cross_notice_before_persisting(restaurant, monkeypatch, operation):
    original = create(restaurant, "15:30", origin="aplicacion", code="810001") if operation == "modify" else None
    before = counts()
    selected = Event()
    original_select = restaurant.repo._seleccionar_mesas
    def selection(*args, **kwargs):
        if kwargs.get("bloquear"):
            selected.set()
        return original_select(*args, **kwargs)
    monkeypatch.setattr(restaurant.repo, "_seleccionar_mesas", selection)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with get_db_session() as blocker:
            blocker.execute(select(Mesa).where(Mesa.id == 1).with_for_update()).scalar_one()
            if operation == "create":
                pending = pool.submit(create, restaurant)
            else:
                pending = pool.submit(restaurant.service.modificar_reserva_confirmada,
                                      original["reserva_id"], DATE, "15:00", 2, origen="whatsapp")
            assert selected.wait(timeout=5)
            assert not pending.done()
            restaurant.clock[0] += timedelta(seconds=2)
        result = pending.result(timeout=10)
    assert result["reason"] == "antelacion_insuficiente"
    assert result["alternatives"] == ["15:30"]
    assert counts() == before
    if original:
        retained = restaurant.repo.obtener_reserva_por_codigo("810001")
        assert retained["hora"] == "15:30"


def test_unchanged_time_modification_near_arrival_preserves_current_rules(restaurant):
    original = create(restaurant, "14:30", origin="aplicacion", code="810002")
    result = restaurant.service.modificar_reserva_confirmada(
        original["reserva_id"], DATE, "14:30", 2, nombre="Nombre Corregido", origen="whatsapp",
    )
    assert result["ok"]
    assert restaurant.repo.obtener_reserva_por_codigo(result["codigo_confirmacion"])["nombre"] == "Nombre Corregido"
    assert counts()[:3] == (1, 1, 2)


def test_changing_arrival_is_blocked_without_changing_code_tables_or_history(restaurant):
    original = create(restaurant, "15:30", origin="aplicacion", code="810003")
    before = counts()
    result = restaurant.service.modificar_reserva_confirmada(original["reserva_id"], DATE, "14:30", 2, origen="voz")
    assert result["reason"] == "antelacion_insuficiente"
    assert counts() == before
    assert restaurant.repo.obtener_reserva_por_codigo("810003")["hora"] == "15:30"


def test_staff_management_api_remains_exempt_with_notice_enabled(restaurant, monkeypatch):
    from fastapi.testclient import TestClient
    from alchify.telephony.server import app
    # Ventana deliberadamente grande: cubre la fecha futura fija también para
    # una fachada nueva que use el reloj real del proceso HTTP.
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 10_000_000)
    # Igual que los tests de API existentes: runtime de prueba ya inyectado,
    # sin lifespan de producción que cargaría recursos externos de Storage.
    client = TestClient(app)
    try:
        login = client.post("/api/v1/auth/login", json={
            "username": "alchiburger", "password": "alchiburger", "client_type": "web",
        })
        assert login.status_code == 200
        client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
        response = client.post("/api/v1/reservas", json={
            "fecha": DATE, "hora": "14:30", "personas": 2, "nombre": "Personal Prueba",
            "telefono": "600111222", "ubicacion_id": "1",
        })
        assert response.status_code == 201, response.text
    finally:
        client.close()
    assert counts()[:3] == (1, 1, 1)


def test_delayed_external_operation_is_recorded_as_blocked_without_a_booking(restaurant, monkeypatch):
    from uuid import uuid4
    from alchify.database.models import ReservationProviderOperation
    from alchify.reservations.providers.operations import ProviderOperationStore
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    provider = Mock()
    provider.name = "covermanager"
    provider.check_availability.return_value = {"available": True}
    restaurant.service.provider = provider
    original_claim = ProviderOperationStore.claim
    def slow_claim(*args, **kwargs):
        claim = original_claim(*args, **kwargs)
        restaurant.clock[0] += timedelta(seconds=2)
        return claim
    monkeypatch.setattr(ProviderOperationStore, "claim", slow_claim)
    key = f"notice-delay-test:{uuid4()}"
    result = restaurant.service.crear_reserva_confirmada(
        DATE, "15:00", 2, "Cliente Prueba", "600111222", origen="voz", operation_key=key,
    )
    assert result["reason"] == "antelacion_insuficiente"
    assert counts() == (0, 0, 0, 0)
    provider.create_reservation.assert_not_called()
    with get_db_session() as session:
        operation = session.scalars(select(ReservationProviderOperation).where(
            ReservationProviderOperation.operation_key == key,
        )).one()
        assert operation.status == "failed"
        assert operation.result["reason"] == "antelacion_insuficiente"


VOICE_SID = "CA" + "1" * 32


def test_voice_call_concurrent_creates_only_one_booking(restaurant):
    def attempt(zone):
        repo = PostgresRepository()
        repo.voice_call_sid = VOICE_SID
        service = ServicioReservasReal(repo, clock=lambda: restaurant.clock[0])
        service._despachar_notificaciones = Mock()
        return create(SimpleNamespace(service=service), zone=zone)

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(attempt, ["1", "2"]))
    assert sum(result["ok"] for result in results) == 1
    assert counts()[:3] == (1, 1, 1)


def test_voice_call_rollback_and_distinct_call(restaurant, monkeypatch):
    repo = restaurant.repo
    repo.voice_call_sid = VOICE_SID
    with monkeypatch.context() as patch:
        patch.setattr(repo, "_crear_evento_notificacion", Mock(side_effect=RuntimeError))
        assert create(restaurant)["reason"] == "error_persistencia"
    assert repo.alta_de_llamada() is None
    assert create(restaurant)["ok"]
    assert create(restaurant, zone="2")["reason"] == "alta_ya_registrada"
    repo.voice_call_sid = "CA" + "2" * 32
    assert create(restaurant, zone="2")["ok"]


def test_voice_call_reconfirmation_after_note_and_reconnect(restaurant, monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "whatsapp")
    from alchify.voice.live.orchestrator import LiveTurnOrchestrator

    repo = restaurant.repo
    repo.voice_call_sid = VOICE_SID
    result = create(restaurant)
    assert result["ok"]

    def reconnect():
        orchestrator = LiveTurnOrchestrator(restaurant.service)
        orchestrator.twilio_booking = True
        orchestrator.twilio_call_sid = VOICE_SID
        return orchestrator

    first = reconnect()
    assert first._procesar_sincrono("guardar_observaciones", {"observaciones": "Silla de ruedas"})["exito"]
    first._procesar_sincrono("abandonar_gestion_reserva", {})
    second = reconnect()
    for proposal in ({}, {"proposal_id": "inventada"}):
        confirmation = second._procesar_sincrono("confirmar_reserva", proposal)
        assert confirmation["reserva_id"] == result["reserva_id"]
        assert confirmation["codigo"] == result["codigo_confirmacion"]
    for changes in (
        {}, {"personas": 3}, {"fecha": "2030-10-07"}, {"hora": "16:00"},
        {"nombre": "Otro cliente"}, {"telefono": "600222333"}, {"ubicacion": "2"},
    ):
        assert second._procesar_sincrono("preparar_reserva", changes)["estado"] == "limite_reservas_por_llamada"
    assert repo.obtener_reserva_por_id(result["reserva_id"])["observaciones"] == "Silla de ruedas"
    assert counts() == (1, 1, 2, 1)
    from alchify.database.models import Llamada
    new_call_row = START_CALL_HISTORY(ConversationAuditService(), telefono="600111222", call_sid=VOICE_SID)
    with get_db_session() as session:
        assert session.get(Llamada, new_call_row).reserva_id == result["reserva_id"]


@pytest.mark.parametrize("uncertain", [False, True])
def test_voice_call_external_rejection_or_uncertainty(restaurant, uncertain):
    from alchify.reservations.providers import ProviderError

    restaurant.repo.voice_call_sid = VOICE_SID
    provider = Mock()
    provider.name = "covermanager"
    restaurant.service.provider = provider
    provider.create_reservation.side_effect = [
        ProviderError("operacion_rechazada", "Rechazada", uncertain=uncertain),
        {"ok": True, "reserva_id": "external-42", "provider": "covermanager", "external_id": "external-42"},
    ]

    first = create(restaurant)
    assert not first["ok"] and first["uncertain"] is uncertain
    result = create(restaurant)
    if uncertain:
        assert result["reason"] == "alta_ya_registrada"
        provider.create_reservation.assert_called_once()
    else:
        assert result["ok"]
        assert create(restaurant)["reason"] == "alta_ya_registrada"
        assert provider.create_reservation.call_count == 2
        keys = {call.args[1].operation_key for call in provider.create_reservation.call_args_list}
        assert len(keys) == 2


def test_voice_call_pending_request_and_cancellation_keep_slot(restaurant):
    from alchify.voice.live.orchestrator import LiveTurnOrchestrator

    restaurant.repo.voice_call_sid = VOICE_SID
    request = restaurant.repo.crear_solicitud_pendiente(
        DATE, "15:00", 2, "Cliente Prueba", "600111222", ubicacion_id="1", origen="voz",
    )
    orchestrator = LiveTurnOrchestrator(restaurant.service)
    orchestrator.twilio_booking = True
    orchestrator.twilio_call_sid = VOICE_SID
    assert orchestrator._procesar_sincrono("confirmar_reserva", {})["estado"] == "pendiente"
    with get_db_session() as session:
        session.execute(update(Reserva).where(Reserva.id == request["reserva_id"]).values(
            estado="cancelada", codigo_confirmacion="012345",
        ))
    assert orchestrator._procesar_sincrono("confirmar_reserva", {})["estado"] == "cancelada"
    assert orchestrator._procesar_sincrono("preparar_reserva", {})["estado"] == "limite_reservas_por_llamada"
    assert counts()[:3] == (1, 0, 1)


def test_voice_call_recovers_remote_result_committed_before_local_response(restaurant):
    from alchify.reservations import voice_call_booking
    from alchify.reservations.providers.operations import ProviderOperationStore

    restaurant.repo.voice_call_sid = VOICE_SID
    provider = "covermanager"
    operation_key = f"voice-recovery-test:{uuid4()}"
    with get_db_session() as session:
        assert voice_call_booking.claim(
            session, Config.RESTAURANT_ID, VOICE_SID,
            result={"uncertain": True, "provider": provider, "operation_key": operation_key},
        )
    store = ProviderOperationStore()
    assert store.claim(provider, operation_key, "create", {"fecha": DATE}).execute
    assert restaurant.repo.alta_de_llamada()["uncertain"]
    store.finish(
        provider, operation_key, status="succeeded",
        result={"ok": True, "reserva_id": "42", "external_id": "42", "provider": provider},
        external_id="42",
    )
    assert restaurant.repo.alta_de_llamada()["external_id"] == "42"


def test_voice_call_slot_is_scoped_to_restaurant(restaurant):
    from alchify.database.models import Restaurant
    from alchify.reservations import voice_call_booking

    other_tenant = f"voice-test-{uuid4().hex}"
    with get_db_session() as session:
        session.add(Restaurant(
            id=other_tenant, name="Otro restaurante", assistant_name="Asistente",
            contact_email="test@example.invalid", initial_greeting="Hola",
            reservation_farewell="Adiós", phone_reservation_farewell="Adiós",
            sms_reservation_template="", sms_cancellation_message="", whatsapp_reservation_template="",
        ))
        session.flush()
        assert voice_call_booking.claim(session, restaurant.repo.restaurant_id, VOICE_SID)
        assert voice_call_booking.claim(session, other_tenant, VOICE_SID)
        assert not voice_call_booking.claim(session, other_tenant, VOICE_SID)
        session.rollback()
