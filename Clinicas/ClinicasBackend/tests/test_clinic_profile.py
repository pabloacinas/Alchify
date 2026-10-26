import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/clinica-alchify"


def load_profile():
    return json.loads((EXAMPLE / "clinic.json").read_text(encoding="utf-8"))


def test_profile_application_is_idempotent_and_context_matches_agenda(db):
    from sqlalchemy import select
    from scripts.configure_clinic import configure
    from alchify_clinics.clinic.runtime import get_clinic_config
    from alchify_clinics.clinic.schedule import schedule_context
    from alchify_clinics.core.prompts import build_live_system_instruction
    from alchify_clinics.config import Config
    from alchify_clinics.database.models import (
        ClinicResource,
        ClinicSchedulePeriod,
        AppUser,
    )

    data = load_profile()
    data["clinic_id"] = Config.CLINIC_ID
    configure(data, EXAMPLE / "assets")
    configure(data, EXAMPLE / "assets")
    with db() as session:
        assert len(session.scalars(select(ClinicResource)).all()) == 6
        assert len(session.scalars(select(ClinicSchedulePeriod)).all()) == 20
        assert len(session.scalars(select(AppUser)).all()) == 1
    old_dir = Config.CLINIC_ASSETS_DIR
    try:
        Config.CLINIC_ASSETS_DIR = str(EXAMPLE / "assets")
        clinic = get_clinic_config()
        prompt = build_live_system_instruction(clinic=clinic)
        assert clinic.appointment_duration_minutes == 30
        assert clinic.name == "Clínica Dental Alchify"
        assert "10:00-14:00, 16:00-21:00" in schedule_context()
        assert "calle de la Sonrisa" in prompt
        assert "Clínica Dental Alchify" in prompt
        assert "Clínica Demo" not in prompt
        assert "agenda de demostración" not in prompt
        assert "cita de prueba" not in prompt
    finally:
        Config.CLINIC_ASSETS_DIR = old_dir


def test_profile_cannot_target_another_tenant(db):
    from scripts.configure_clinic import configure

    with pytest.raises(ValueError, match="CLINIC_ID"):
        configure(load_profile(), EXAMPLE / "assets")


@pytest.mark.parametrize(
    "mutation", ["escape", "overlap", "missing", "extra", "template"]
)
def test_invalid_profile_rejected_before_database_write(tmp_path, mutation):
    from scripts.configure_clinic import validate_profile

    data = copy.deepcopy(load_profile())
    assets = EXAMPLE / "assets"
    if mutation == "escape":
        data["resources"][0]["path"] = "../clinic.json"
    elif mutation == "overlap":
        data["weekly_schedule"]["intervals"].append(["13:00", "16:30"])
    elif mutation == "missing":
        data["resources"][0]["path"] = "missing.md"
    elif mutation == "extra":
        data["clinic"]["assistant_transfer_phone"] = "+34600000009"
    else:
        assets = tmp_path
        (assets / "prompt.md").write_text("Unsafe {clinic_name.__class__}")
        data["resources"] = [{"type": "system_prompt", "path": "prompt.md"}]
    with pytest.raises((ValueError, FileNotFoundError)):
        validate_profile(data, assets)


def test_empty_twilio_token_cannot_authorize_public_calls(db, monkeypatch):
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
    from twilio.request_validator import RequestValidator
    from alchify_clinics.config import Config
    from alchify_clinics.telephony.server import app

    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", True)
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "")
    monkeypatch.setattr(Config, "TELEFONIA_PUBLIC_HOST", "clinic.example")
    with TestClient(app) as client:
        # Even a mathematically valid signature made with the known empty string fails.
        signature = RequestValidator("").compute_signature(
            "https://clinic.example/voice", {}
        )
        response = client.post(
            "/voice", data={}, headers={"x-twilio-signature": signature}
        )
        assert response.status_code == 503
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/media"):
                pytest.fail("Unauthenticated media was accepted")
        monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "isolated-test-token")
        signature = RequestValidator("isolated-test-token").compute_signature(
            "https://clinic.example/voice", {}
        )
        # No CallSid means no prewarm/generation: exercise the actual signed TwiML route.
        response = client.post(
            "/voice", data={}, headers={"x-twilio-signature": signature}
        )
        assert response.status_code == 200
        assert 'url="wss://clinic.example/media"' in response.text
