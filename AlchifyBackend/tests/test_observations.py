from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy import text, delete
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util import load_python_file
from fastapi.testclient import TestClient

from alchify.config import Config
from alchify.api.schemas.reservas import ReservaCrear, ReservaActualizar
from alchify.database.models import MessageDelivery, NotificationEvent, Reserva, ReservaMesa, Mesa
from alchify.database.repository import PostgresRepository
from alchify.notifications.push import _payload
from alchify.reservations.domain import UpdateReservationCommand
from alchify.reservations.management_service import ManagementService
from alchify.reservations.observations import normalize_observations
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.reservations.service import ServicioReservasReal
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.prompt import _observations_rule
from alchify.voice.live.tools import ejecutar_herramienta_live
from tests.test_manual_confirmation import _future_request_time


def test_api_notes_create_patch_and_staff_confirmation(db_session, monkeypatch):
    from alchify.telephony.server import app
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'complete')
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', True)
    client = TestClient(app)
    login = client.post('/api/v1/auth/login', json={'username': 'alchiburger', 'password': 'alchiburger', 'client_type': 'web'})
    client.headers.update({'Authorization': f"Bearer {login.json()['access_token']}"})
    future = _future_request_time()
    payload = dict(fecha=future.strftime('%Y-%m-%d'), hora=future.strftime('%H:%M'), personas=2, nombre='Ana', telefono='600123456', ubicacion_id='1', observaciones=' Trona ')
    response = client.post('/api/v1/reservas', json=payload)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created['estado'] == 'confirmada' and created['observaciones'] == 'Trona'
    booking_url = f"/api/v1/reservas/{created['id']}"
    update = client.patch(booking_url, json={'nombre': 'Ana María'})
    assert update.status_code == 200 and update.json()['observaciones'] == 'Trona'
    code = update.json()['codigo_confirmacion']
    for notes, expected in [('Alergia a frutos secos', 'Alergia a frutos secos'), ('   ', None), ('Carrito', 'Carrito'), (None, None)]:
        update = client.patch(booking_url, json={'observaciones': notes, 'notificar': True})
        assert update.status_code == 200, update.text
        assert update.json()['observaciones'] == expected
        assert update.json()['codigo_confirmacion'] == code
    assert client.patch(booking_url, json={'observaciones': 'x' * 1001}).status_code == 422
    assert client.post('/api/v1/reservas', json={**payload, 'observaciones': 'x' * 1001}).status_code == 422
    historical = db_session.scalars(select(NotificationEvent).order_by(NotificationEvent.id)).all()
    assert historical[0].snapshot['observaciones'] == 'Trona'
    assert historical[-1].snapshot['observaciones'] is None


def test_manual_confirmation_migration_backfill_and_downgrade_guard(db_session):
    repository = PostgresRepository()
    created = repository.crear_solicitud_pendiente(_future_request_time(), 2, 'Ana', '600123456', '1')
    migration = load_python_file(str(Path(__file__).resolve().parents[1] / 'alembic' / 'versions'), 'c8e1f2a3b4d5_manual_reservation_confirmation.py')
    with Operations.context(MigrationContext.configure(db_session.connection())):
        with pytest.raises(RuntimeError, match='solicitudes de confirmación manual'):
            migration.downgrade()
        db_session.execute(text("UPDATE reservas SET modo_servicio='basic' WHERE id=:id"), {'id': created['reserva_id']})
        migration.downgrade()
        migration.upgrade()
        assert db_session.scalar(text('SELECT confirmacion_manual FROM reservas WHERE id=:id'), {'id': created['reserva_id']}) is True
    db_session.commit()


def test_acceptance_concurrency_assigns_capacity_once(db_session):
    db_session.execute(delete(Mesa))
    db_session.add(Mesa(capacidad=2, ubicacion_id='1'))
    db_session.commit()
    repository = PostgresRepository()
    ids = [repository.crear_solicitud_pendiente(_future_request_time(), 2, name, '600123456', '1')['reserva_id'] for name in ('Ana', 'Eva')]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda booking_id: PostgresRepository().decidir_solicitud(booking_id, aceptar=True, user_id=1), ids))
    assert sum(bool(result['ok']) for result in results) == 1
    assert [result['reason'] for result in results if not result['ok']] == ['sin_disponibilidad']
    assert db_session.scalar(select(func.count()).select_from(Reserva)) == 2
    assert db_session.scalar(select(func.count()).select_from(ReservaMesa)) == 1
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent).where(NotificationEvent.event_type == 'aceptacion')) == 1
    from alchify.analytics.service import AnalyticsService
    events = list(db_session.scalars(select(NotificationEvent)))
    metrics = AnalyticsService._activity(events)
    assert metrics['reservas_recibidas'] == 1 and metrics['reservas_alchify'] == 1


def test_voice_notes_only_keep_receipt_and_skip_assignment(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'sms')
    repository = PostgresRepository()
    created = repository.crear_reserva_confirmada(_future_request_time(), 2, 'Ana', '600123456', '1', '812345', origen='voz')
    current = repository.obtener_reserva_por_id(created['reserva_id'])
    service = SimpleNamespace(obtener_reserva_por_codigo=repository.obtener_reserva_por_codigo, actualizar_observaciones=repository.actualizar_observaciones)
    result = ejecutar_herramienta_live('modificar_reserva', {'codigo': '812345', 'fecha': current['fecha_local'], 'hora': current['hora_local'], 'personas': 2, 'ubicacion': '1', 'observaciones': 'Trona'}, SimpleNamespace(servicio=service))
    assert result['exito'], result
    assert 'comprobante' not in result
    updated = repository.obtener_reserva_por_id(current['id'])
    assert updated['codigo_confirmacion'] == '812345' and updated['mesas'] == current['mesas']
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == 1


@pytest.mark.parametrize('manual', [False, True])
def test_voice_proposal_preserves_early_notes_and_late_corrections(db_session, monkeypatch, manual):
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'complete')
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', manual)
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'sms')
    service = ServicioReservasReal()
    monkeypatch.setattr(service, '_despachar_notificaciones', lambda *args: None)
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=service))
    orchestrator.registrar_turno_cliente('Necesitamos una trona y llevamos carrito.')
    orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Trona; carrito'})
    orchestrator.registrar_turno_cliente('Dos personas en Comedor, a nombre de Ana, teléfono 684633443')
    future = _future_request_time()
    proposed = orchestrator._procesar_sincrono('preparar_reserva', dict(fecha=future.strftime('%Y-%m-%d'), hora=future.strftime('%H:%M'), personas=2, ubicacion='Comedor', nombre='Ana', telefono='684633443'))
    assert proposed['estado'] == 'propuesta_preparada', proposed
    assert orchestrator._obtener_propuesta_pendiente()['datos']['observaciones'] == 'Trona; carrito'
    orchestrator.registrar_turno_asistente('Esta es la propuesta. ¿La confirmas?')
    orchestrator.registrar_turno_cliente('Sí, adelante.')
    result = orchestrator._procesar_sincrono('confirmar_reserva', {'proposal_id': proposed['proposal_id']})
    assert result['exito'], result
    booking_id = result['reserva_id']
    before = service.obtener_reserva_por_id(booking_id)
    assert before['observaciones'] == 'Trona; carrito'
    assert before['estado'] == ('pendiente' if manual else 'confirmada')
    receipts = db_session.scalar(select(func.count()).select_from(MessageDelivery))
    orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Trona; alergia a frutos secos'})
    updated = service.obtener_reserva_por_id(booking_id)
    assert updated['observaciones'] == 'Trona; alergia a frutos secos'
    assert updated['codigo_confirmacion'] == before['codigo_confirmacion']
    assert updated['mesas'] == before['mesas']
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == receipts
    events = db_session.scalar(select(func.count()).select_from(NotificationEvent))
    orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Trona; alergia a frutos secos'})
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == events


def test_whatsapp_request_keeps_notes_and_remains_visible_when_flag_is_disabled(db_session, monkeypatch):
    from alchify.whatsapp_chatbot import WhatsAppChatbotService
    from tests.test_whatsapp_chatbot import _interpretation
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'complete')
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', True)
    service = ServicioReservasReal()
    monkeypatch.setattr(service, '_despachar_notificaciones', lambda *args: None)
    chatbot = WhatsAppChatbotService(service)
    future = _future_request_time()
    state = {}
    proposal, _ = chatbot._process('Necesito reservar', 'whatsapp:+34600111222', state, [], _interpretation('create', name='Ana García', date=future.strftime('%Y-%m-%d'), time=future.strftime('%H:%M'), people=2, location='Comedor', notes='Trona'))
    assert '¿Confirmas?' in proposal, proposal
    response, _ = chatbot._process('Sí', 'whatsapp:+34600111222', state, [], _interpretation('confirm'))
    assert 'Todavía no está confirmada' in response, response
    record = db_session.scalar(select(Reserva))
    assert record.estado == 'pendiente' and record.observaciones == 'Trona'
    assert db_session.scalar(select(func.count()).select_from(ReservaMesa)) == 0
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == 0
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', False)
    management = ManagementService(service)
    listing = management.listar_solicitudes(desde=None, hasta=None, estado=None, query=None, limit=100, cursor=None)
    assert [item['id'] for item in listing['items']] == [record.id]
    management.actualizar_solicitud(record.id, {'nombre': 'Ana'})
    assert management.obtener_solicitud(record.id)['observaciones'] == 'Trona'
    management.actualizar_solicitud(record.id, {'observaciones': None})
    assert management.obtener_solicitud(record.id)['observaciones'] is None


def test_confirmation_policy_does_not_change_staff_or_integrated(monkeypatch):
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'complete')
    monkeypatch.setattr(Config, 'RESERVATIONS_REQUIRE_CONFIRMATION', True)
    assert all(requires_restaurant_confirmation(origin) for origin in ('voz', 'whatsapp', 'asistente_textual'))
    assert not requires_restaurant_confirmation('aplicacion')
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'integrated')
    assert not requires_restaurant_confirmation('voz')
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'basic')
    monkeypatch.setattr(Config, 'APP_ENV', 'development')
    with pytest.raises(RuntimeError, match='basic se ha retirado'):
        Config.validate_runtime()


@pytest.mark.parametrize('value, expected', [(None, None), ('   ', None), (' Trona y carrito ', 'Trona y carrito')])
def test_optional_notes_contract(value, expected):
    assert normalize_observations(value) == expected
    assert ReservaActualizar(observaciones=value).observaciones == expected


def test_notes_validation_and_patch_presence():
    with pytest.raises(ValueError):
        ReservaActualizar(observaciones='x' * 1001)
    with pytest.raises(ValueError):
        ReservaActualizar(observaciones={'trona': True})
    assert 'observaciones' not in ReservaActualizar(nombre='Ana').model_fields_set
    assert 'observaciones' in ReservaActualizar(observaciones=None).model_fields_set


def test_draft_notes_survive_proposals_corrections_and_abandonment():
    service = Mock()
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=service))
    assert orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Trona; carrito'})['silencioso']
    data = orchestrator._normalizar_datos({'nombre': 'Ana'})
    assert data['observaciones'] == 'Trona; carrito'
    orchestrator._crear_propuesta('reserva', data)
    orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Solo trona; sin carrito'})
    assert orchestrator._obtener_propuesta_pendiente()['datos']['observaciones'] == 'Solo trona; sin carrito'
    orchestrator._procesar_sincrono('abandonar_gestion_reserva', {})
    assert 'observaciones' not in orchestrator._normalizar_datos({'nombre': 'Otra persona'})
    service.actualizar_observaciones.assert_not_called()


def test_late_notes_only_update_the_server_bound_reservation():
    service = Mock()
    service.actualizar_observaciones.return_value = {'ok': True, 'changed': True}
    service.obtener_reserva_por_id.return_value = {'actualizado_en': 'new-version'}
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=service))
    orchestrator._reserva_observaciones_id = 17
    orchestrator._reserva_observaciones_version = 'expected-version'
    assert orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'Alergia a frutos secos'})['exito']
    service.actualizar_observaciones.assert_called_once_with(17, 'Alergia a frutos secos', origen='voz', version_esperada='expected-version')
    assert orchestrator._reserva_observaciones_version == 'new-version'
    assert not orchestrator._procesar_sincrono('guardar_observaciones', {'observaciones': 'X', 'reserva_id': 99})['exito']


def test_prompt_distinguishes_clear_ambiguity_from_routine_questions():
    rule = _observations_rule()
    assert 'no ante cualquier duda' in rule
    assert 'dos adultos y dos niños' in rule
    assert 'no insistas' in rule
    assert 'Nunca preguntes por observaciones al final' in rule
    assert 'una sola vez' in rule
    assert 'sin una pregunta ni una confirmación adicional' in rule


def test_push_notes_highlight_and_legacy_event():
    event = SimpleNamespace(snapshot={
        'nombre': 'Ana', 'observaciones': 'Alergia ' + 'x' * 200,
        'ubicacion_id': '1', 'ubicacion': 'Terraza', 'codigo_confirmacion': '812345',
    }, event_type='modificacion', reservation_id=1, id=2)
    payload = _payload(event, sound=False)
    assert '⚠️ CON OBSERVACIONES' in payload['title']
    assert len(payload['body'].split('Observaciones: ')[1]) == 160
    assert 'zona Terraza' in payload['body']
    assert 'código 812345' in payload['body']
    del event.snapshot['observaciones']
    assert _payload(event, sound=False)['title'] == 'Reserva modificada por Alchify'


def test_notes_only_preserve_code_tables_and_receipts(db_session):
    repository = PostgresRepository()
    created = repository.crear_reserva_confirmada(_future_request_time(), 2, 'Ana', '600123456', '1', '812345', origen='voz')
    detail = repository.obtener_reserva_por_id(created['reserva_id'])
    message_count = db_session.scalar(select(func.count()).select_from(MessageDelivery))
    event_count = db_session.scalar(select(func.count()).select_from(NotificationEvent))
    management = ManagementService(SimpleNamespace(
        obtener_reserva_por_id=repository.obtener_reserva_por_id,
        actualizar_observaciones=repository.actualizar_observaciones,
    ))
    command = UpdateReservationCommand(fecha=detail['fecha_local'], hora=detail['hora_local'], personas=detail['personas'], nombre=detail['nombre'], telefono=detail['telefono'], ubicacion_id=detail['ubicacion_id'], modo_asignacion='automatica', mesa_pks=(), observaciones='Trona', notificar=True)
    result = management.modificar_reserva(detail['id'], command)
    assert result['observaciones'] == 'Trona'
    assert result['codigo_confirmacion'] == detail['codigo_confirmacion']
    assert result['mesas'] == detail['mesas']
    assert result['inicio'] == detail['inicio']
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == message_count
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == event_count + 1
    assert repository.actualizar_observaciones(detail['id'], 'Trona', origen='voz')['changed'] is False
    repository.actualizar_observaciones(detail['id'], None, origen='voz')
    assert repository.obtener_reserva_por_id(detail['id'])['observaciones'] is None


def test_requests_remain_pending_without_capacity_and_keep_notes(db_session, monkeypatch):
    repository = PostgresRepository()
    created = repository.crear_solicitud_pendiente(_future_request_time(), 2, 'Ana', '600123456', '1', observaciones='Silla de ruedas')
    detail = repository.obtener_reserva_por_id(created['reserva_id'])
    assert detail['modo_servicio'] == 'complete' and detail['confirmacion_manual']
    repository.actualizar_observaciones(detail['id'], 'Silla de ruedas; trona', origen='voz')
    assert db_session.scalar(select(func.count()).select_from(ReservaMesa)) == 0
    monkeypatch.setattr(repository, '_seleccionar_mesas', lambda *args, **kwargs: [])
    assert repository.decidir_solicitud(detail['id'], aceptar=True, user_id=1)['reason'] == 'sin_disponibilidad'
    current = repository.obtener_reserva_por_id(detail['id'])
    assert current['estado'] == 'pendiente' and current['observaciones'] == 'Silla de ruedas; trona'
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) == 0


def test_notes_writes_respect_tenant_and_version(db_session):
    repository = PostgresRepository()
    created = repository.crear_solicitud_pendiente(_future_request_time(), 2, 'Ana', '600123456', '1')
    detail = repository.obtener_reserva_por_id(created['reserva_id'])
    assert repository.actualizar_observaciones(detail['id'], 'Trona', version_esperada='stale')['reason'] == 'reserva_cambiada'
    other = PostgresRepository()
    other.restaurant_id = 'another-restaurant'
    assert other.actualizar_observaciones(detail['id'], 'Trona')['reason'] == 'no_encontrada'
    assert repository.obtener_reserva_por_id(detail['id'])['observaciones'] is None
