import pytest

from alchify_realtime_test.models import RestaurantProfile
from alchify_realtime_test.settings import Settings


def make_settings(database_url: str) -> Settings:
    return Settings(
        gcp_project_id="alchify",
        test_agent_model="gemini-3.7-flash",
        test_agent_location="global",
        live_model="gemini-live-2.5-flash-native-audio",
        live_location="europe-southwest1",
        live_voice="Kore",
        database_url=database_url,
        max_turns=12,
        session_timeout_seconds=120,
    )


def test_rejects_non_test_database():
    settings = make_settings("postgresql+psycopg://user:pass@localhost:5432/alchify")
    with pytest.raises(RuntimeError, match="test"):
        settings.validate()


def test_rejects_remote_database():
    settings = make_settings("postgresql+psycopg://user:pass@example.com:5432/alchify_test")
    with pytest.raises(RuntimeError, match="local"):
        settings.validate()


def test_configures_external_channels_as_disabled(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    profile = RestaurantProfile(name="Local", restaurant_id="local-test", api_url="http://localhost", assets_dir=str(tmp_path / "assets"))
    settings = make_settings("postgresql+psycopg://user:pass@localhost:5432/alchify_test")
    settings.configure_backend_environment(profile)
    assert __import__("os").environ["SMS_ENABLED"] == "false"
    assert __import__("os").environ["WHATSAPP_ENABLED"] == "false"
    assert __import__("os").environ["CALL_TRANSFER_ENABLED"] == "false"


def test_whatsapp_mode_enables_only_the_local_chatbot(tmp_path):
    (tmp_path / "assets").mkdir()
    profile = RestaurantProfile(name="Local", restaurant_id="local-test", api_url="http://localhost", assets_dir=str(tmp_path / "assets"))
    settings = make_settings("postgresql+psycopg://user:pass@localhost:5432/alchify_test")

    settings.configure_backend_environment(profile, channel="whatsapp")

    environment = __import__("os").environ
    assert environment["WHATSAPP_ENABLED"] == "false"
    assert environment["WHATSAPP_CHATBOT_ENABLED"] == "true"
