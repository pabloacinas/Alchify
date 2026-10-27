"""Centro compartido y cola push sobre PostgreSQL real."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from alchify.config import Config
from alchify.database.models import MessageDelivery, NotificationEvent, PushDelivery, PushSubscription
from alchify.database.repository import PostgresRepository
from alchify.notifications.push import PushResult
from alchify.notifications.service import NotificationService
from alchify.telephony.server import app
from alchify.restaurant.runtime import get_restaurant_config


@pytest.fixture
def client(db_session):
    instance = TestClient(app)
    login = instance.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert login.status_code == 200
    instance.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
    return instance


def _future_open() -> tuple[str, str, datetime]:
    now = datetime.now(ZoneInfo("Europe/Madrid"))
    kitchen_periods = [
        item for item in get_restaurant_config().schedule_periods if item.period_type == "kitchen"
    ]
    open_days = {item.weekday for item in kitchen_periods}
    for offset in range(2, 30):
        day = (now + timedelta(days=offset)).date()
        if day.weekday() in open_days:
            hour = max(item.start_time for item in kitchen_periods if item.weekday == day.weekday()).strftime("%H:%M")
            return day.isoformat(), hour, datetime.fromisoformat(f"{day.isoformat()}T{hour}:00").replace(
                tzinfo=ZoneInfo("Europe/Madrid")
            )
    raise AssertionError("No open day")


def _subscribe_web(client) -> int:
    response = client.post(
        "/api/v1/notificaciones/suscripciones",
        json={
            "platform": "web",
            "endpoint": "https://push.example.test/subscription",
            "p256dh": "public-key",
            "auth": "auth-secret",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_eventos_del_asistente_lectura_compartida_y_datos_reserva(client, db_session):
    _subscribe_web(client)
    fecha, hora, inicio = _future_open()
    result = PostgresRepository().crear_reserva_confirmada(
        inicio, 2, "Desde Alchify", "+34 600 200 001", "1", origen="asistente_textual"
    )
    assert result["ok"] is True

    listing = client.get("/api/v1/notificaciones")
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert len(items) == 1
    event = items[0]
    assert event["tipo"] == "alta"
    assert event["datos"]["fecha"] == fecha
    assert event["datos"]["codigo_confirmacion"] == result["codigo_confirmacion"]
    assert event["datos"]["ubicacion"]
    assert event["datos"]["origen_reserva"] == "asistente_textual"
    assert client.get("/api/v1/notificaciones/conteo").json() == {"no_leidas": 1}

    marked = client.post(f"/api/v1/notificaciones/{event['id']}/lectura")
    assert marked.status_code == 204
    second_session = TestClient(app)
    login = second_session.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    second_session.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
    assert second_session.get("/api/v1/notificaciones/conteo").json() == {"no_leidas": 0}


def test_operaciones_de_aplicacion_dejan_historial_y_envian_push(client, db_session, monkeypatch):
    _subscribe_web(client)
    monkeypatch.setattr(
        "alchify.notifications.service.send_push",
        lambda *args, **kwargs: PushResult(True),
    )
    fecha, hora, _inicio = _future_open()
    manual = client.post(
        "/api/v1/reservas",
        json={
            "fecha": fecha,
            "hora": hora,
            "personas": 2,
            "nombre": "Camarero",
            "telefono": "+34 600 200 010",
            "ubicacion_id": "1",
        },
    )
    assert manual.status_code == 201, manual.text
    listing = client.get("/api/v1/notificaciones").json()["items"]
    assert len(listing) == 1
    assert listing[0]["tipo"] == "alta"
    assert listing[0]["origen"] == "aplicacion"
    db_session.expire_all()
    deliveries = db_session.execute(select(PushDelivery).order_by(PushDelivery.id)).scalars().all()
    assert len(deliveries) == 1
    assert deliveries[0].status == "sent"
    assert listing[0]["datos"]["ubicacion"]
    assert listing[0]["datos"]["codigo_confirmacion"] == manual.json()["codigo_confirmacion"]

    codigo_anterior = manual.json()["codigo_confirmacion"]
    modificada = client.patch(
        f"/api/v1/reservas/{manual.json()['id']}",
        json={"nombre": "Camarero editado"},
    )
    assert modificada.status_code == 200, modificada.text
    assert modificada.json()["codigo_confirmacion"] != codigo_anterior
    historial = client.get("/api/v1/notificaciones").json()["items"]
    assert len(historial) == 2
    assert historial[0]["tipo"] == "modificacion"
    assert historial[0]["origen"] == "aplicacion"
    assert historial[0]["datos"]["ubicacion"]
    assert historial[0]["datos"]["codigo_confirmacion"] == modificada.json()["codigo_confirmacion"]
    db_session.expire_all()
    deliveries = db_session.execute(select(PushDelivery).order_by(PushDelivery.id)).scalars().all()
    assert len(deliveries) == 2
    assert all(delivery.status == "sent" for delivery in deliveries)

    cancelada = client.post(f"/api/v1/reservas/{manual.json()['id']}/cancelacion", json={})
    assert cancelada.status_code == 200, cancelada.text
    historial = client.get("/api/v1/notificaciones").json()["items"]
    assert len(historial) == 3
    assert historial[0]["tipo"] == "cancelacion"
    assert historial[0]["datos"]["ubicacion"]
    assert historial[0]["datos"]["codigo_confirmacion"] == modificada.json()["codigo_confirmacion"]
    assert historial[0]["datos"]["mesas"]
    db_session.expire_all()
    deliveries = db_session.execute(select(PushDelivery).order_by(PushDelivery.id)).scalars().all()
    assert len(deliveries) == 3
    assert all(delivery.status == "sent" for delivery in deliveries)

    assistant = PostgresRepository().crear_reserva_confirmada(
        _inicio + timedelta(hours=3), 2, "Asistente", "+34 600 200 011", "1", origen="voz"
    )
    repository = PostgresRepository()
    assert repository.cancelar_reserva(assistant["reserva_id"], origen="voz") == "cancelada"
    assert repository.cancelar_reserva(assistant["reserva_id"], origen="voz") == "ya_cancelada"
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 5


def test_solicitud_incluye_zona_origen_observaciones_y_push(client, db_session):
    _subscribe_web(client)
    _fecha, _hora, inicio = _future_open()
    result = PostgresRepository().crear_solicitud_pendiente(
        inicio,
        3,
        "Solicitud",
        "+34 600 200 012",
        "1",
        origen="voz",
        observaciones="Necesita trona",
    )
    assert result["ok"] is True

    event = client.get("/api/v1/notificaciones").json()["items"][0]
    assert event["tipo"] == "solicitud"
    assert event["datos"]["estado"] == "pendiente"
    assert event["datos"]["ubicacion"]
    assert event["datos"]["codigo_confirmacion"] is None
    assert event["datos"]["origen_reserva"] == "voz"
    assert event["datos"]["observaciones"] == "Necesita trona"
    assert event["datos"]["mesas"] == []
    assert db_session.scalar(select(func.count()).select_from(PushDelivery)) == 1


def test_dispatch_no_deja_push_sin_cupo_por_backlog_de_mensajes(monkeypatch):
    service = NotificationService()
    monkeypatch.setattr(service, "_check_expo_receipts", lambda **kwargs: None)
    monkeypatch.setattr(
        service,
        "_dispatch_message_pending",
        lambda *, limit: {"claimed": limit, "sent": limit, "retried": 0, "dead": 0},
    )
    push_limits = []

    def dispatch_push(*, limit):
        push_limits.append(limit)
        return {"claimed": 1, "sent": 1, "retried": 0, "dead": 0}

    monkeypatch.setattr(service, "_dispatch_push_pending", dispatch_push)
    result = service.dispatch_pending(limit=20)
    assert push_limits == [20]
    assert result == {"claimed": 21, "sent": 21, "retried": 0, "dead": 0}


def test_dispatch_reintenta_y_desactiva_destino_invalido(client, db_session, monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    subscription_id = _subscribe_web(client)
    _fecha, _hora, inicio = _future_open()
    result = PostgresRepository().crear_reserva_confirmada(
        inicio, 2, "Push", "+34 600 200 020", "1", origen="voz"
    )
    assert result["ok"] is True
    monkeypatch.setattr(
        "alchify.notifications.service.send_push",
        lambda *args, **kwargs: PushResult(False, "gone", invalid_destination=True),
    )
    monkeypatch.setattr(
        "alchify.messaging.sms.enviar_comprobante_reserva_async",
        lambda *args, **kwargs: {"ok": True, "provider_sid": "SM-test"},
    )
    monkeypatch.setattr(
        "alchify.messaging.whatsapp.enviar_comprobante_reserva_async",
        lambda *args, **kwargs: {"ok": True, "provider_sid": "SM-test"},
    )

    dispatch = NotificationService().dispatch_pending()
    assert dispatch == {"claimed": 2, "sent": 1, "retried": 0, "dead": 1}
    db_session.expire_all()
    subscription = db_session.get(PushSubscription, subscription_id)
    assert subscription.active is False
    delivery = db_session.execute(select(PushDelivery)).scalar_one()
    assert delivery.status == "dead"
    message = db_session.execute(select(MessageDelivery)).scalar_one()
    assert message.status == "sent"
    assert message.provider_sid == "SM-test"


def test_reserva_de_voz_encola_comprobante_transaccional(db_session, monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    _fecha, _hora, inicio = _future_open()
    result = PostgresRepository().crear_reserva_confirmada(
        inicio, 2, "Outbox", "+34 684 633 443", "1", origen="voz"
    )
    assert result["ok"] is True

    delivery = db_session.execute(select(MessageDelivery)).scalar_one()
    assert delivery.status == "pending"
    assert delivery.channel in {"sms", "whatsapp"}
    assert delivery.payload["codigo_confirmacion"] == result["codigo_confirmacion"]
    assert delivery.payload["telefono"] == "+34 684 633 443"


def test_mark_all_and_internal_dispatch_auth(client, db_session):
    _fecha, _hora, inicio = _future_open()
    repository = PostgresRepository()
    for index in range(2):
        result = repository.crear_reserva_confirmada(
            inicio + timedelta(hours=index * 3),
            2,
            f"Evento {index}",
            f"+34 600 200 03{index}",
            "1",
            origen="asistente_textual",
        )
        assert result["ok"] is True
    marked = client.post("/api/v1/notificaciones/lectura-todas")
    assert marked.json() == {"marcadas": 2}
    assert client.get("/api/v1/notificaciones/conteo").json() == {"no_leidas": 0}
    assert client.post("/internal/v1/notificaciones/despachar").status_code == 401


def test_filtros_publicos_de_bandeja_y_conteo(client, db_session):
    _fecha, _hora, inicio = _future_open()
    PostgresRepository().crear_reserva_confirmada(inicio, 2, 'Filtro', '+34 600 200 040', '1', origen='voz')
    assert len(client.get('/api/v1/notificaciones?tipo_gestion=reserva').json()['items']) == 1
    assert client.get('/api/v1/notificaciones?tipo_gestion=pedido').json()['items'] == []
    assert client.get('/api/v1/notificaciones/conteo?tipo_gestion=reserva').json() == {'no_leidas': 1}
    assert client.get('/api/v1/notificaciones/conteo?tipo_gestion=pedido').json() == {'no_leidas': 0}
    assert client.get('/api/v1/notificaciones?tipo_gestion=otro').status_code == 422
    assert client.get('/api/v1/notificaciones/conteo?tipo_gestion=otro').status_code == 422
