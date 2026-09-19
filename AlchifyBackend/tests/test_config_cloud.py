import pytest

from alchify import config as config_module
from alchify.config import (
    Config,
    DEFAULT_GEMINI_LIVE_MODEL,
    DEFAULT_GEMINI_TEXT_LOCATION,
    DEFAULT_GEMINI_TEXT_MODEL,
)


def test_assistant_max_party_size_defaults_and_opt_out(monkeypatch):
    monkeypatch.delenv("ASSISTANT_MAX_PARTY_SIZE", raising=False)
    assert config_module._assistant_max_party_size() == 20
    monkeypatch.setenv("ASSISTANT_MAX_PARTY_SIZE", "")
    assert config_module._assistant_max_party_size() == 0
    monkeypatch.setenv("ASSISTANT_MAX_PARTY_SIZE", "0")
    assert config_module._assistant_max_party_size() == 0
    monkeypatch.setenv("ASSISTANT_MAX_PARTY_SIZE", "19")
    assert config_module._assistant_max_party_size() == 19


def test_assistant_max_party_size_rejects_invalid_values(monkeypatch):
    for value in ("-1", "veinte"):
        monkeypatch.setenv("ASSISTANT_MAX_PARTY_SIZE", value)
        with pytest.raises(ValueError):
            config_module._assistant_max_party_size()


def test_modelos_por_defecto_separan_texto_y_live():
    assert DEFAULT_GEMINI_TEXT_MODEL == "gemini-3.5-flash-lite"
    assert DEFAULT_GEMINI_LIVE_MODEL == "gemini-live-2.5-flash-native-audio"
    assert DEFAULT_GEMINI_TEXT_LOCATION == "eu"
    assert Config.GEMINI_WHATSAPP_LOCATION == "eu"
    assert Config.GEMINI_WHATSAPP_MODEL == "gemini-3.5-flash"
    assert Config.GEMINI_LIVE_PROVIDER == "vertex"
    assert Config.WHATSAPP_RATE_LIMIT == 50
    assert Config.WHATSAPP_RATE_WINDOW_MINUTES == 60


def test_construye_database_url_para_socket_cloud_sql(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_USER", "user@example")
    monkeypatch.setenv("DB_PASSWORD", "p@ss/word")
    monkeypatch.setenv("DB_NAME", "alchify")
    monkeypatch.setenv("INSTANCE_CONNECTION_NAME", "project:europe-southwest1:instance")

    url = config_module._database_url()

    assert url.startswith("postgresql+psycopg://user%40example:p%40ss%2Fword@/alchify?")
    assert "host=%2Fcloudsql%2Fproject%3Aeurope-southwest1%3Ainstance" in url


def test_duracion_historica_en_horas_se_convierte_a_minutos(monkeypatch):
    monkeypatch.delenv("RESERVATION_DURATION_MINUTES", raising=False)
    monkeypatch.setenv("RESERVATION_DURATION_HOURS", "3")

    assert config_module._reservation_duration_override_minutes() == 180


def test_duracion_en_minutos_tiene_precedencia(monkeypatch):
    monkeypatch.setenv("RESERVATION_DURATION_MINUTES", "150")
    monkeypatch.setenv("RESERVATION_DURATION_HOURS", "3")

    assert config_module._reservation_duration_override_minutes() == 150


def _configurar_produccion_whatsapp(monkeypatch, *, chatbot_enabled: bool) -> None:
    monkeypatch.setattr(Config, "APP_ENV", "production")
    monkeypatch.setattr(Config, "DATABASE_URL", "postgresql+psycopg://configured")
    monkeypatch.setattr(Config, "GCP_PROJECT_ID", "project")
    monkeypatch.setattr(Config, "RESTAURANT_ID", "alchi-burger")
    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_BUCKET", "alchi-burger-assets")
    monkeypatch.setattr(Config, "TWILIO_ACCOUNT_SID", "ACconfigured")
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "configured")
    monkeypatch.setattr(Config, "TWILIO_WHATSAPP_FROM_NUMBER", "+34123456789")
    monkeypatch.setattr(Config, "TELEFONIA_PUBLIC_HOST", "https://example.com")
    monkeypatch.setattr(Config, "MESSAGE_MODEL", "whatsapp")
    monkeypatch.setattr(Config, "APP_JWT_SECRET", "production-jwt")
    monkeypatch.setattr(Config, "INTERNAL_DISPATCH_SECRET", "production-dispatch")
    monkeypatch.setattr(Config, "AUTH_COOKIE_SECURE", True)
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", chatbot_enabled)


def test_produccion_permite_desactivar_firmas_twilio_expresamente(monkeypatch):
    _configurar_produccion_whatsapp(monkeypatch, chatbot_enabled=False)
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", False)

    Config.validate_runtime()


def test_produccion_permite_sid_alternativo_vacio_si_chatbot_esta_activo(monkeypatch):
    _configurar_produccion_whatsapp(monkeypatch, chatbot_enabled=True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)
    monkeypatch.setattr(Config, "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT", "")

    Config.validate_runtime()


def test_liveness_sigue_disponible_y_readiness_falla_si_configuracion_no_carga(monkeypatch):
    from fastapi.testclient import TestClient
    from alchify.telephony import server

    monkeypatch.setattr(server, "STARTUP_ERROR", "RestaurantRuntimeError: recurso ausente")
    client = TestClient(server.app)
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503
    assert client.get("/api/v1/ubicaciones").status_code == 503
