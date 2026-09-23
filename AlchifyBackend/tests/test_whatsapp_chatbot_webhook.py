from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from alchify.config import Config
from alchify.telephony import server
from alchify.whatsapp_chatbot import webhook


@pytest.fixture(autouse=True)
def avoid_database_usage_tracking(monkeypatch):
    # El webhook se prueba sin una base operativa; la medición se verifica aparte.
    monkeypatch.setattr(webhook.BillingUsageService, "record_capability", lambda *_args, **_kwargs: None)


class FakeRepository:
    def obtener_reserva_activa_por_telefono(self, _phone):
        return None


def test_webhook_delega_en_chatbot_y_envia_su_respuesta(monkeypatch):
    chatbot = MagicMock()
    chatbot.process_message.return_value = {
        "response": "Esta es la información del local.",
        "duplicate": False,
        "intent": "faq",
    }
    sender = MagicMock()
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", True)
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", False)
    monkeypatch.setattr(server, "STARTUP_ERROR", None)
    monkeypatch.setattr(server.app.state, "whatsapp_chatbot_service", chatbot, raising=False)
    monkeypatch.setattr(webhook, "whatsapp_enviar_directo", sender)

    response = TestClient(server.app).post(
        "/whatsapp/reply",
        data={
            "From": "whatsapp:+34600111222",
            "Body": "¿A qué hora abrís?",
            "MessageSid": "SM123",
        },
    )

    assert response.status_code == 200
    chatbot.process_message.assert_called_once_with(
        phone="whatsapp:+34600111222",
        body="¿A qué hora abrís?",
        message_sid="SM123",
    )
    sender.assert_called_once_with(
        "whatsapp:+34600111222",
        "Esta es la información del local.",
    )


def test_webhook_no_reenvia_la_respuesta_de_un_messagesid_duplicado(monkeypatch):
    chatbot = MagicMock()
    chatbot.process_message.return_value = {
        "response": "Respuesta ya enviada",
        "duplicate": True,
        "intent": "faq",
    }
    sender = MagicMock()
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", True)
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", False)
    monkeypatch.setattr(server, "STARTUP_ERROR", None)
    monkeypatch.setattr(server.app.state, "whatsapp_chatbot_service", chatbot, raising=False)
    monkeypatch.setattr(webhook, "whatsapp_enviar_directo", sender)

    response = TestClient(server.app).post(
        "/whatsapp/reply",
        data={
            "From": "whatsapp:+34600111222",
            "Body": "hola",
            "MessageSid": "SM123",
        },
    )

    assert response.status_code == 200
    sender.assert_not_called()


def test_webhook_desactivado_no_procesa_ni_responde_a_cancelar(monkeypatch):
    sender = MagicMock()
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", False)
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", False)
    monkeypatch.setattr(server, "STARTUP_ERROR", None)
    chatbot = MagicMock()
    monkeypatch.setattr(server.app.state, "whatsapp_chatbot_service", chatbot, raising=False)
    monkeypatch.setattr(webhook, "whatsapp_enviar_directo", sender)

    response = TestClient(server.app).post(
        "/whatsapp/reply",
        data={
            "From": "whatsapp:+34600111222",
            "Body": "CANCELAR 123456",
            "MessageSid": "SM-desactivado",
        },
    )

    assert response.status_code == 200
    sender.assert_not_called()
    chatbot.process_message.assert_not_called()
