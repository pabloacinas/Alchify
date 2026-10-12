"""PostgreSQL coverage for normalization and the supported service modes."""

from datetime import timedelta
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util import load_python_file
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from alchify.config import Config
from alchify.database.models import Ubicacion
from alchify.database.repository import PostgresRepository
from tests.test_manual_confirmation import _future_request_time
from tests.test_multirestaurant import _restaurant


@pytest.fixture
def mode_migration():
    return load_python_file(
        str(Path(__file__).resolve().parents[1] / "alembic" / "versions"),
        "e0a3b4c5d6f7_reservation_service_modes.py",
    )


def _run(session, operation):
    with Operations.context(MigrationContext.configure(session.connection())):
        operation()


def _reservations(session):
    return {
        row["id"]: row
        for row in session.scalars(text("SELECT to_jsonb(r) FROM reservas r"))
    }


def _related_rows(session):
    # These fixed table names are internal test constants, never user input.
    return {
        table: list(session.scalars(text(
            f"SELECT to_jsonb(r) FROM {table} r ORDER BY to_jsonb(r)::text"
        )))
        for table in ("reservas_mesas", "notification_events", "message_deliveries", "llamadas")
    }


def _historical_requests(session, migration):
    _run(session, migration.downgrade)
    repository = PostgresRepository(session_factory=lambda: session)
    start = _future_request_time()
    confirmed = repository.crear_reserva_confirmada(start, 2, "Confirmada", "600123456", "1")
    pending = repository.crear_solicitud_pendiente(start + timedelta(weeks=1), 2, "Pendiente", "600123457", "1", observaciones="Trona")
    session.execute(text(
        "UPDATE reservas SET modo_servicio = 'basic', confirmacion_manual = false "
        "WHERE id IN (:confirmed, :pending) AND restaurant_id = :restaurant"
    ), {"confirmed": confirmed["reserva_id"], "pending": pending["reserva_id"], "restaurant": Config.RESTAURANT_ID})

    other = "service-mode-test"
    session.add(_restaurant(other))
    session.flush()
    session.add(Ubicacion(id="1", restaurant_id=other, nombre="Comedor"))
    session.flush()
    for index, state in enumerate(("pendiente", "confirmada", "cancelada", "finalizada")):
        session.execute(text("""
            INSERT INTO reservas
                (restaurant_id, ubicacion_id, inicio, fin, personas, nombre, telefono,
                 telefono_normalizado, estado, modo_servicio, confirmacion_manual,
                 codigo_confirmacion, observaciones, decidida_en, motivo_decision)
            VALUES (:restaurant, '1', :start, :finish, 2, :name, '600123458', '600123458',
                    :state, 'basic', false, :code, 'Acceso adaptado', :decided, :reason)
        """), {
            "restaurant": other, "start": start + timedelta(weeks=index),
            "finish": start + timedelta(weeks=index, hours=1), "state": state,
            "name": state, "code": None if state == "pendiente" else f"OLD{index}",
            "decided": None if state == "pendiente" else start - timedelta(days=1),
            "reason": "Rechazada por el restaurante" if state == "cancelada" else None,
        })
    # These current records must not be classified as historical manual requests.
    repository.crear_reserva_confirmada(start + timedelta(weeks=2), 2, "Automática", "600123459", "1")
    repository.crear_solicitud_pendiente(start + timedelta(weeks=3), 2, "Manual", "600123460", "1")
    session.execute(text("""
        INSERT INTO reservas
            (restaurant_id, ubicacion_id, inicio, fin, personas, nombre, telefono,
             telefono_normalizado, modo_servicio, codigo_confirmacion)
        VALUES (:restaurant, '1', :start, :finish, 2, 'Integrada', '600123461',
                '600123461', 'integrated', 'EXT001')
    """), {"restaurant": other, "start": start, "finish": start + timedelta(hours=1)})
    return pending["reserva_id"]


def test_normalization_preserves_all_tenants_states_and_related_records(db_session, mode_migration):
    with db_session.begin_nested() as scenario:
        pending_id = _historical_requests(db_session, mode_migration)
        before = _reservations(db_session)
        related = _related_rows(db_session)
        assert related["reservas_mesas"] and related["notification_events"]

        _run(db_session, mode_migration.upgrade)
        expected = {
            identifier: ({**row, "modo_servicio": "complete", "confirmacion_manual": True}
                         if row["modo_servicio"] == "basic" else row)
            for identifier, row in before.items()
        }
        assert _reservations(db_session) == expected
        assert _related_rows(db_session) == related

        repository = PostgresRepository(session_factory=lambda: db_session)
        assert repository.obtener_reserva_por_id(pending_id)["confirmacion_manual"] is True
        decision = repository.decidir_solicitud(pending_id, aceptar=True, user_id=1)
        assert decision["ok"] is True
        accepted = repository.obtener_reserva_por_id(pending_id)
        assert accepted["estado"] == "confirmada" and accepted["mesa_pks"]
        assert accepted["observaciones"] == "Trona"
        scenario.rollback()


def test_downgrade_preserves_normalized_manual_requests(db_session, mode_migration):
    with db_session.begin_nested() as scenario:
        _historical_requests(db_session, mode_migration)
        _run(db_session, mode_migration.upgrade)
        normalized = _reservations(db_session)
        related = _related_rows(db_session)
        _run(db_session, mode_migration.downgrade)
        assert _reservations(db_session) == normalized
        assert _related_rows(db_session) == related
        _run(db_session, mode_migration.upgrade)
        assert _reservations(db_session) == normalized
        scenario.rollback()


def test_failed_constraint_change_rolls_back_normalization(db_session, mode_migration, monkeypatch):
    with db_session.begin_nested() as scenario:
        _historical_requests(db_session, mode_migration)
        before = _reservations(db_session)

        def fail_constraint(*_args, **_kwargs):
            raise RuntimeError("simulated constraint failure")

        with pytest.raises(RuntimeError, match="simulated constraint failure"):
            with db_session.begin_nested(), monkeypatch.context() as patch:
                patch.setattr(mode_migration.op, "create_check_constraint", fail_constraint)
                _run(db_session, mode_migration.upgrade)
        assert _reservations(db_session) == before
        constraint = db_session.scalar(text("""
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'reservas'::regclass AND conname = 'reservas_modo_servicio_check'
        """))
        assert "basic" in constraint
        scenario.rollback()


@pytest.mark.parametrize("mode", ["basic", "unknown"])
def test_database_rejects_unsupported_service_modes(db_session, mode):
    repository = PostgresRepository()
    pending = repository.crear_solicitud_pendiente(_future_request_time(), 2, "Ana", "600123456", "1")
    with pytest.raises(IntegrityError, match="reservas_modo_servicio_check"):
        with db_session.begin_nested():
            db_session.execute(text("UPDATE reservas SET modo_servicio = :mode WHERE id = :id"), {
                "mode": mode, "id": pending["reserva_id"],
            })
    row = _reservations(db_session)[pending["reserva_id"]]
    assert row["modo_servicio"] == "complete" and row["confirmacion_manual"] is True


def test_integrated_readiness_still_blocks_pending_manual_requests(db_session, monkeypatch):
    from alchify.telephony.server import _comprobar_base_de_datos

    repository = PostgresRepository()
    request = repository.crear_solicitud_pendiente(_future_request_time(), 2, "Ana", "600123456", "1")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    with pytest.raises(RuntimeError, match="solicitudes de confirmación manual pendientes"):
        _comprobar_base_de_datos()
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    assert repository.decidir_solicitud(request["reserva_id"], aceptar=False, user_id=1)["ok"] is True
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    _comprobar_base_de_datos()
