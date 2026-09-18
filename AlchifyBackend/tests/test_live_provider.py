from __future__ import annotations

import pytest

from alchify.config import Config
from alchify.economics.service import CallEconomicsRecorder
from alchify.llm import client as text_client_module
from alchify.voice.live import client as live_client_module
from alchify.whatsapp_chatbot import interpreter as interpreter_module
from alchify.whatsapp_chatbot.agent import WhatsAppConversationAgent


class _ClientCapture:
    def __init__(self):
        self.calls: list[dict] = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return object()


@pytest.fixture(autouse=True)
def _reset_client_singletons():
    live_client_module._cliente_live = None
    text_client_module._cliente_instancia = None
    interpreter_module._vertex_client = None
    yield
    live_client_module._cliente_live = None
    text_client_module._cliente_instancia = None
    interpreter_module._vertex_client = None


def test_live_vertex_is_the_backward_compatible_default(monkeypatch):
    capture = _ClientCapture()
    monkeypatch.setattr(live_client_module.genai, "Client", capture)
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", "vertex")
    monkeypatch.setattr(Config, "GCP_PROJECT_ID", "alchify-test")
    monkeypatch.setattr(Config, "GEMINI_LIVE_LOCATION", "europe-southwest1")

    live_client_module.obtener_cliente_live()

    assert capture.calls[0]["vertexai"] is True
    assert capture.calls[0]["project"] == "alchify-test"
    assert capture.calls[0]["location"] == "europe-southwest1"
    assert capture.calls[0]["http_options"].api_version == "v1beta1"
    assert live_client_module.obtener_metadatos_economia_live() == (
        "vertex-ai-live",
        "europe-southwest1",
    )


def test_live_gemini_api_uses_only_api_key(monkeypatch):
    capture = _ClientCapture()
    monkeypatch.setattr(live_client_module.genai, "Client", capture)
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", "gemini_api")
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "test-key")

    live_client_module.obtener_cliente_live()

    assert capture.calls[0] == {"api_key": "test-key"}
    assert live_client_module.obtener_metadatos_economia_live() == (
        "gemini-api-live",
        "global",
    )


def test_gemini_api_live_config_omits_vertex_transparent_resumption(monkeypatch):
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", "gemini_api")
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "test-key")

    config = live_client_module.crear_configuracion_live("Eres Alchi.")

    assert config.session_resumption.handle is None
    assert config.session_resumption.transparent is None
    assert config.speech_config.language_code is None
    assert config.realtime_input_config.automatic_activity_detection.disabled is True


def test_vertex_live_config_keeps_language_code(monkeypatch):
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", "vertex")

    config = live_client_module.crear_configuracion_live("Eres Alchi.")

    assert config.speech_config.language_code == Config.LIVE_LANGUAGE
    assert config.realtime_input_config.automatic_activity_detection.disabled is True


@pytest.mark.parametrize("provider,key,error", [
    ("unknown", "", "GEMINI_LIVE_PROVIDER"),
    ("gemini_api", "", "GEMINI_API_KEY"),
])
def test_live_provider_validation_fails_explicitly(monkeypatch, provider, key, error):
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", provider)
    monkeypatch.setattr(Config, "GEMINI_API_KEY", key)

    with pytest.raises(RuntimeError, match=error):
        Config.validate_live_provider()


def test_text_and_whatsapp_clients_remain_vertex_when_live_uses_api_key(monkeypatch):
    capture = _ClientCapture()
    monkeypatch.setattr(text_client_module.genai, "Client", capture)
    monkeypatch.setattr(interpreter_module.genai, "Client", capture)
    monkeypatch.setattr(Config, "GEMINI_LIVE_PROVIDER", "gemini_api")
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(Config, "GCP_PROJECT_ID", "alchify-test")
    monkeypatch.setattr(Config, "GEMINI_TEXT_LOCATION", "eu")
    monkeypatch.setattr(Config, "GEMINI_WHATSAPP_LOCATION", "eu")

    text_client_module.obtener_cliente()
    interpreter_module._get_vertex_client()
    agent = WhatsAppConversationAgent(service=object())
    agent._vertex_client()

    assert len(capture.calls) == 3
    assert all(call["vertexai"] is True for call in capture.calls)
    assert all("api_key" not in call for call in capture.calls)


def test_economics_recorder_keeps_gemini_api_service_for_unpriced_models():
    recorder = CallEconomicsRecorder(
        call_id=4,
        restaurant_id="alchi-burger",
        model="future-live-model",
        region="global",
        service="gemini-api-live",
    )

    exported = recorder.export()

    assert exported["service"] == "gemini-api-live"
    assert exported["region"] == "global"
