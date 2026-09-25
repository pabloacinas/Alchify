from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from alchify.api.routers.settings import RestaurantSettingsUpdate
from alchify.config import Config
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import settings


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
