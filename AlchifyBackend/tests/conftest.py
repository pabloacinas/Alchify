"""Fixtures PostgreSQL explícitas y seguras para las pruebas de integración."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest


@pytest.fixture(autouse=True)
def bloquear_envios_externos_en_pruebas(monkeypatch):
    """Impide que cualquier prueba contacte con Twilio u otro destinatario real.

    Las pruebas deben validar la petición al adaptador mediante mocks, nunca
    enviar SMS o WhatsApp. Se cubren tanto los adaptadores como el alias que
    usa directamente el webhook de WhatsApp.
    """
    from alchify.messaging import sms, whatsapp
    from alchify.telephony import server as telefonia_server

    def envio_bloqueado(*_args, **_kwargs):
        return None

    monkeypatch.setattr(whatsapp, "_enviar", envio_bloqueado)
    monkeypatch.setattr(sms, "_enviar", envio_bloqueado)
    monkeypatch.setattr(telefonia_server, "whatsapp_enviar_directo", envio_bloqueado)


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "").strip()
if TEST_DATABASE_URL:
    # Debe establecerse antes de importar Config/engine en los módulos de tests.
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def _assert_test_database(url: str) -> None:
    parsed = urlsplit(url)
    database_name = parsed.path.lstrip("/").lower()
    if not database_name or not any(token in database_name for token in ("test", "pytest")):
        raise RuntimeError(
            "TEST_DATABASE_URL debe apuntar a una base cuyo nombre incluya 'test' o 'pytest'; "
            "no se ejecutarán pruebas destructivas sobre la base de desarrollo."
        )


@pytest.fixture(scope="session")
def db_engine():
    if not TEST_DATABASE_URL:
        pytest.skip("Configura TEST_DATABASE_URL para ejecutar tests PostgreSQL.")
    _assert_test_database(TEST_DATABASE_URL)

    from sqlalchemy import inspect
    from alchify.database.engine import engine

    tables = set(inspect(engine).get_table_names())
    expected = {
        "ubicaciones",
        "mesas",
        "reservas",
        "reservas_mesas",
        "app_users",
        "refresh_sessions",
        "notification_events",
        "notification_reads",
        "push_settings",
        "push_subscriptions",
        "push_deliveries",
        "alembic_version",
    }
    missing = expected - tables
    if missing:
        pytest.fail(
            f"La base de test no está migrada. Ejecuta 'alembic upgrade head'. Faltan: {sorted(missing)}"
        )
    return engine


@pytest.fixture(scope="function")
def db_session(db_engine):
    from sqlalchemy import text
    from alchify.database.engine import SessionLocal
    from alchify.database.seed import seed_database

    session = SessionLocal()
    try:
        session.execute(
            text(
                "TRUNCATE TABLE push_deliveries, push_subscriptions, push_settings, notification_reads, "
                "notification_events, refresh_sessions, app_users, reservas_mesas, reservas, mesas, ubicaciones "
                "RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
        seed_database(session_context=session)
        session.commit()
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(scope="function")
def repository(db_engine):
    from alchify.database.repository import PostgresRepository

    # El repositorio usa una sesión real por operación; el aislamiento lo
    # garantiza el TRUNCATE del fixture sobre una base exclusivamente de tests.
    return PostgresRepository()


@pytest.fixture(scope="function")
def postgres_connection(db_engine):
    """Conexión independiente para comprobar constraints y transacciones reales."""
    connection = db_engine.connect()
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture(scope="function")
def fresh_installation():
    """Instala una base vacía con Alembic y la puebla con el seed real.

    No depende de ``db_engine`` para poder comprobar una base con esquema
    vacío. La URL se valida antes de cualquier operación destructiva.
    """
    from alembic import command
    from alembic.config import Config as AlembicConfig
    from sqlalchemy import text

    from alchify.config import Config
    from alchify.database.engine import dispose_engine, engine
    from alchify.database.seed import seed_database

    if not TEST_DATABASE_URL:
        pytest.skip("Configura TEST_DATABASE_URL para ejecutar tests PostgreSQL.")
    _assert_test_database(TEST_DATABASE_URL)
    if engine is None or Config.DATABASE_URL != TEST_DATABASE_URL:
        pytest.fail("La instalación limpia debe usar exactamente TEST_DATABASE_URL.")

    dispose_engine()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))

    # Alembic necesita el ini del backend para resolver script_location.
    alembic_config = AlembicConfig(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(alembic_config, "head")
    seed_database()

    try:
        yield
    finally:
        dispose_engine()
