"""Fixtures PostgreSQL explícitas y seguras para las pruebas de integración."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

os.environ.setdefault("RESTAURANT_ID", "alchi-burger")
os.environ.setdefault("INITIAL_APP_USERNAME", "alchiburger")
os.environ.setdefault("INITIAL_APP_PASSWORD", "alchiburger")


def _bootstrap_manifest() -> dict:
    return {
        "id": "alchi-burger", "name": "Alchi Burger", "assistant_name": "Alchi",
        "timezone": "Europe/Madrid", "language": "es-ES",
        "reservation_duration_minutes": 60, "max_party_size": 40,
        "contact_email": "admin@alchify.co", "active": True, "numeracion_por_zona": False,
        "messages": {
            "initial_greeting": "Hola", "reservation_farewell": "Adiós",
            "phone_reservation_farewell": "Adiós",
            "sms_reservation_template": "{codigo}", "sms_cancellation_message": "{nombre}",
            "whatsapp_reservation_template": "{codigo}",
        },
        "locations": [{"id": "1", "name": "Comedor"}, {"id": "2", "name": "Terraza"}],
        "tables": [
            *({"id": item, "location_id": "1", "capacity": 4 if item <= 5 else 2} for item in range(1, 11)),
            *({"id": item, "location_id": "2", "capacity": 4} for item in range(11, 16)),
        ],
        "schedule_periods": [
            {"weekday": day, "type": kind, "start": start, "end": end}
            for day in range(2, 7)
            for kind, start, end in (
                ("opening", "10:00", "17:00"), ("opening", "19:00", "00:00"),
                ("kitchen", "13:00", "15:30"), ("kitchen", "20:30", "23:00"),
            )
        ],
        "schedule_exceptions": [],
        "resources": [
            {"type": "system_prompt", "object_path": "prompts/system.md", "required": True},
            {"type": "greeting_audio", "object_path": "audio/greeting.wav", "required": True},
        ],
    }


def _test_wav() -> bytes:
    import io
    import wave
    target = io.BytesIO()
    with wave.open(target, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(b"\x00\x00" * 160)
    return target.getvalue()


@pytest.fixture(autouse=True)
def configurar_restaurante_runtime_de_prueba(monkeypatch):
    from datetime import time
    from alchify.restaurant.runtime import (
        RestaurantRuntimeConfig, SchedulePeriod, configure_restaurant,
    )
    periods = tuple(
        SchedulePeriod(day, kind, time.fromisoformat(start), time.fromisoformat(end))
        for day in range(2, 7)
        for kind, start, end in (
            ("opening", "10:00", "17:00"), ("opening", "19:00", "00:00"),
            ("kitchen", "13:00", "15:30"), ("kitchen", "20:30", "23:00"),
        )
    )
    configure_restaurant(RestaurantRuntimeConfig(
        restaurant_id="alchi-burger", name="Alchi Burger", assistant_name="Alchi",
        timezone="Europe/Madrid", language="es-ES", reservation_duration_minutes=60,
        max_party_size=40, contact_email="admin@alchify.co",
        initial_greeting="¡Hola! Bienvenido a Alchi Burger, ¿En qué puedo ayudarle?",
        reservation_farewell="¡Muchas gracias por elegir Alchi Burger, hasta pronto!",
        phone_reservation_farewell="Reserva confirmada. ¡Hasta pronto!",
        sms_reservation_template="Alchi Burger: Hola {nombre}. Tu mesa queda reservada el {fecha} a las {hora}, para {personas} personas en {ubicacion}. Codigo {codigo}.",
        sms_cancellation_message="Alchi Burger: Reserva de {nombre} cancelada.",
        whatsapp_reservation_template="Reserva confirmada en Alchi Burger, {nombre}: {fecha} {hora}, {personas}, {ubicacion}. Tu código de reserva es: {codigo}. Si necesitas anularla, responde CANCELAR {codigo} a este mensaje.",
        locations=({"id": "1", "nombre": "Comedor"}, {"id": "2", "nombre": "Terraza"}),
        tables=(), schedule_periods=periods, schedule_exceptions=(),
        system_prompt_template="Eres {assistant_name}, de {restaurant_name}. Ubicaciones: {locations}.\n{schedule_context}\n{documents_context}\n{specific_instructions}",
        specific_instructions="", documents_context="carta",
        greeting_wavs={
            "buenos_dias": _test_wav(),
            "buenas_tardes": _test_wav(),
            "buenas_noches": _test_wav(),
        },
    ))
    # Las pruebas de conversación usan una instantánea sin acceder a la base ni a Storage.
    from alchify.restaurant import documents
    monkeypatch.setattr(documents, "current_documents_context", lambda: "carta")
    # Las pruebas de prompt no consultan políticas ni cartas de una BD implícita.
    from alchify.restaurant import catalog
    monkeypatch.setattr(catalog, "catalog_context", lambda: "Carta estructurada de prueba")


@pytest.fixture(autouse=True)
def bloquear_envios_externos_en_pruebas(monkeypatch):
    """Impide que cualquier prueba contacte con Twilio u otro destinatario real.

    Las pruebas deben validar la petición al adaptador mediante mocks, nunca
    enviar SMS o WhatsApp. Se cubren tanto los adaptadores como el alias que
    usa directamente el webhook de WhatsApp.
    """
    from alchify.messaging import sms, whatsapp
    from alchify.whatsapp_chatbot import webhook as whatsapp_webhook
    from alchify.telephony.history import ConversationAuditService

    def envio_bloqueado(*_args, **_kwargs):
        return None

    monkeypatch.setattr(whatsapp, "_enviar", envio_bloqueado)
    monkeypatch.setattr(sms, "_enviar", envio_bloqueado)
    monkeypatch.setattr(whatsapp_webhook, "whatsapp_enviar_directo", envio_bloqueado)
    monkeypatch.setattr(ConversationAuditService, "iniciar_llamada", lambda *_args, **_kwargs: None)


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
        "voice_call_bookings",
        "app_users",
        "refresh_sessions",
        "notification_events",
        "notification_reads",
        "push_settings",
        "push_subscriptions",
        "push_deliveries",
        "message_deliveries",
        "whatsapp_chat_sessions",
        "billing_plans",
        "billing_plan_components",
        "billing_subscriptions",
        "billing_subscription_restaurants",
        "billing_usage_events",
        "call_economics",
        "call_cost_components",
        "call_ai_usage_events",
        "pricing_catalog",
        "fx_rates",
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
    from scripts.bootstrap_restaurant import bootstrap

    session = SessionLocal()
    try:
        session.execute(
            text(
                "TRUNCATE TABLE voice_call_bookings, pedido_lineas, pedidos, productos_pedido, billing_usage_events, billing_subscription_restaurants, billing_subscriptions, billing_plan_components, billing_plans, "
                "whatsapp_chat_sessions, message_deliveries, push_deliveries, push_subscriptions, push_settings, notification_reads, "
                "notification_events, call_ai_usage_events, call_cost_components, call_economics, llamadas, refresh_sessions, app_users, reservas_mesas, reservas, mesas, ubicaciones "
                "RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
        bootstrap(_bootstrap_manifest())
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
    from scripts.bootstrap_restaurant import bootstrap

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
    bootstrap(_bootstrap_manifest())
    seed_database()

    try:
        yield
    finally:
        dispose_engine()
