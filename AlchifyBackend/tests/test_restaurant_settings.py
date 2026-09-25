from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from alchify.api.routers.settings import AssistantSettingsUpdate, RestaurantSettingsUpdate
from alchify.config import Config
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import settings
from alchify.restaurant import runtime


def test_restaurant_settings_are_persisted_for_service_tenant(monkeypatch):
    row = SimpleNamespace(
        name="Antes", timezone="Europe/Madrid", contact_email="antes@example.com",
        reservation_duration_minutes=60, max_party_size=20,
    )
    queries = []

    class Session:
        def execute(self, query):
            queries.append(str(query))
            return self

        def scalar_one(self):
            return row

    @contextmanager
    def session():
        yield Session()

    refreshed = []
    monkeypatch.setattr(settings, "get_db_session", session)
    monkeypatch.setattr(settings, "refresh_restaurant_scalars", lambda **kwargs: refreshed.append(kwargs))
    monkeypatch.setattr(Config, "RESERVATION_DURATION_OVERRIDE_MINUTES", None)
    values = {
        "name": "Nuevo nombre", "timezone": "Europe/London", "contact_email": "hola@example.com",
        "reservation_duration_minutes": 90, "max_party_size": 12,
    }

    assert settings.update_general_settings(values) == values
    assert refreshed == [{"force": True}]
    assert all("restaurantes.id" in query for query in queries)
    assert all(Config.RESTAURANT_ID not in query for query in queries)  # Tenant como parámetro SQL.


def test_invalid_timezone_and_service_override_are_rejected(monkeypatch):
    values = {
        "name": "Local", "timezone": "No/Existe", "contact_email": "hola@example.com",
        "reservation_duration_minutes": 90, "max_party_size": 12,
    }
    with pytest.raises(ReservationDomainError) as invalid:
        settings.update_general_settings(values)
    assert invalid.value.code == "ajustes_invalidos"

    monkeypatch.setattr(Config, "RESERVATION_DURATION_OVERRIDE_MINUTES", 60)
    values["timezone"] = "Europe/Madrid"
    with pytest.raises(ReservationDomainError) as locked:
        settings.update_general_settings(values)
    assert locked.value.code == "ajustes_invalidos"


def test_editing_other_fields_preserves_duration_behind_override(monkeypatch):
    row = SimpleNamespace(
        name="Antes", timezone="Europe/Madrid", contact_email="antes@example.com",
        reservation_duration_minutes=90, max_party_size=20,
    )

    class Session:
        def execute(self, _query):
            return self

        def scalar_one(self):
            return row

    @contextmanager
    def session():
        yield Session()

    monkeypatch.setattr(settings, "get_db_session", session)
    monkeypatch.setattr(settings, "refresh_restaurant_scalars", lambda **_kwargs: None)
    monkeypatch.setattr(Config, "RESERVATION_DURATION_OVERRIDE_MINUTES", 60)
    result = settings.update_general_settings({
        "name": "Después", "timezone": "Europe/Madrid", "contact_email": "hola@example.com",
        "reservation_duration_minutes": 60, "max_party_size": 20,
    })
    assert row.name == "Después"
    assert row.reservation_duration_minutes == 90
    assert result["reservation_duration_minutes"] == 60


def test_restaurant_settings_payload_rejects_extra_or_invalid_data():
    values = {
        "name": "Local", "timezone": "Europe/Madrid", "contact_email": "hola@example.com",
        "reservation_duration_minutes": 60, "max_party_size": 10,
    }
    assert RestaurantSettingsUpdate(**values).name == "Local"
    with pytest.raises(ValidationError):
        RestaurantSettingsUpdate(**{**values, "max_party_size": 0})
    with pytest.raises(ValidationError):
        RestaurantSettingsUpdate(**{**values, "secret": "no"})


def test_assistant_settings_are_saved_for_service_tenant(monkeypatch):
    row = SimpleNamespace(
        assistant_voice=None, assistant_dynamic_greeting=None,
        assistant_transfer_phone=None, assistant_transfer_enabled=None,
    )
    queries = []

    class Session:
        def execute(self, query):
            queries.append(str(query))
            return self

        def scalar_one(self):
            return row

    @contextmanager
    def session():
        yield Session()

    refreshed = []
    monkeypatch.setattr(settings, "get_db_session", session)
    monkeypatch.setattr(settings, "refresh_restaurant_scalars", lambda **kwargs: refreshed.append(kwargs))
    monkeypatch.setattr(settings, "assistant_settings", lambda: {"saved": True})
    monkeypatch.setattr(Config, "TWILIO_SMS_FROM_NUMBER", "+34999999999")

    assert settings.update_assistant_settings({
        "voice": "Kore", "greeting_mode": "dynamic",
        "transfer_phone": "+34900111222", "transfer_enabled": True,
    }) == {"saved": True}
    assert (row.assistant_voice, row.assistant_dynamic_greeting, row.assistant_transfer_phone, row.assistant_transfer_enabled) == (
        "Kore", True, "+34900111222", True,
    )
    assert refreshed == [{"force": True}]
    assert "restaurantes.id" in queries[0]


def test_assistant_settings_reject_bad_phone_and_missing_wav(monkeypatch):
    values = {"voice": "Kore", "greeting_mode": "dynamic", "transfer_phone": "900111222", "transfer_enabled": True}
    with pytest.raises(ReservationDomainError):
        settings.update_assistant_settings(values)
    with pytest.raises(ValidationError):
        AssistantSettingsUpdate(**{**values, "greeting_mode": "unknown"})

    class Session:
        def execute(self, _query):
            return self

        def scalar_one(self):
            return SimpleNamespace()

        def scalars(self):
            return self

        def all(self):
            return []

    @contextmanager
    def session():
        yield Session()

    monkeypatch.setattr(settings, "get_db_session", session)
    monkeypatch.setattr(settings, "_resource_reader", lambda: lambda _path: b"")
    values.update(greeting_mode="prerecorded", transfer_phone=None, transfer_enabled=False)
    with pytest.raises(ReservationDomainError) as missing:
        settings.update_assistant_settings(values)
    assert missing.value.code == "ajustes_invalidos"


def test_changing_voice_with_recorded_greeting_requires_matching_audio(monkeypatch):
    row = SimpleNamespace(assistant_voice="Kore")
    resource = SimpleNamespace(resource_type="greeting_audio", object_path="audio/greeting.wav")

    class Result:
        def __init__(self, value):
            self.value = value

        def scalar_one(self):
            return self.value

        def scalars(self):
            return self

        def all(self):
            return self.value

    class Session:
        def execute(self, query):
            return Result([resource] if "restaurant_resources" in str(query) else row)

    @contextmanager
    def session():
        yield Session()

    monkeypatch.setattr(settings, "get_db_session", session)
    def missing_audio(path):
        raise FileNotFoundError(path)

    monkeypatch.setattr(settings, "_resource_reader", lambda: missing_audio)
    monkeypatch.setattr(settings, "_load_greeting_wavs", lambda *_args, **_kwargs: {"buenos_dias": b"wav"})
    with pytest.raises(ReservationDomainError) as missing:
        settings.update_assistant_settings({
            "voice": "Umbriel", "greeting_mode": "prerecorded",
            "transfer_phone": None, "transfer_enabled": False,
        })
    assert "WAV" in missing.value.message


def test_assistant_settings_refresh_runtime_and_transfer_gate(monkeypatch):
    row = SimpleNamespace(
        name="Alchi Burger", timezone="Europe/Madrid", contact_email="admin@alchify.co",
        reservation_duration_minutes=60, max_party_size=40, assistant_voice="Kore",
        assistant_dynamic_greeting=True, assistant_transfer_phone="+34900111222",
        assistant_transfer_enabled=True,
    )

    class Session:
        def execute(self, _query):
            return self

        def scalar_one(self):
            return row

    @contextmanager
    def session():
        yield Session()

    monkeypatch.setattr(runtime, "get_db_session", session)
    for name in ("LIVE_VOICE_NAME", "SALUDO_GRABACION", "TRANSFER_PHONE_NUMBER", "CALL_TRANSFER_ENABLED", "TRANSFER_ENABLED"):
        monkeypatch.setattr(Config, name, getattr(Config, name))
    runtime.refresh_restaurant_scalars(force=True)
    assert settings.assistant_settings() == {
        "voice": "Kore", "greeting_mode": "dynamic",
        "transfer_phone": "+34900111222", "transfer_enabled": True,
    }
