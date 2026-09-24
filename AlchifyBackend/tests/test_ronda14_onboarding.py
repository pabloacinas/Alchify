import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from alchify.assistant_policy import grupo_supera_limite_asistente
from alchify.billing.sample_data import ensure_example_billing
from alchify.billing.service import BillingOverviewService
from alchify.database.models import Restaurant
from alchify.database.repository import PostgresRepository
from alchify.restaurant.runtime import configure_restaurant, get_restaurant_config


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = BACKEND_ROOT.parent
MANIFEST_PATH = BACKEND_ROOT / "scripts" / "ronda14.manifest.json"
ASSETS_ROOT = BACKEND_ROOT / "scripts" / "ronda14-assets"


@pytest.fixture(scope="module")
def manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def test_manifiesto_define_identidad_mesas_y_recursos_sin_wav(manifest):
    assert manifest["id"] == "ronda14"
    assert manifest["name"] == "Ronda 14"
    assert manifest["messages"]["initial_greeting"] == "Gracias por llamar a Ronda 14. ¿En qué puedo ayudarte?"
    assert manifest["reservation_duration_minutes"] == 105
    assert manifest["max_party_size"] == 50
    assert manifest["locations"] == [
        {"id": "mesa-baja", "name": "Mesa baja"},
        {"id": "mesa-alta", "name": "Mesa alta"},
    ]
    assert [table["capacity"] for table in manifest["tables"] if table["location_id"] == "mesa-baja"] == [2, 2, 2, 4, 4, 4, 6, 8]
    assert [table["capacity"] for table in manifest["tables"] if table["location_id"] == "mesa-alta"] == [2, 2, 4, 4, 6]
    assert sum(table["capacity"] for table in manifest["tables"]) == 50
    assert [resource["object_path"] for resource in manifest["resources"]] == [
        "prompts/system.md",
        "instructions/restaurant.md",
        "context/ronda14.md",
        "context/carta.md",
        "context/horario.md",
    ]
    assert all(resource["type"] != "greeting_audio" for resource in manifest["resources"])


def test_horario_estructurado_coincide_con_ronda14(manifest):
    kitchen = {
        (item["weekday"], item["start"], item["end"])
        for item in manifest["schedule_periods"]
        if item["type"] == "kitchen"
    }
    assert not any(day == 0 for day, _start, _end in kitchen)
    assert kitchen == {
        (1, "13:00", "16:00"), (1, "20:30", "23:00"),
        (2, "13:00", "16:00"), (2, "20:30", "23:00"),
        (3, "13:00", "16:00"), (3, "20:30", "23:00"),
        (4, "13:00", "16:00"), (4, "20:30", "23:30"),
        (5, "13:00", "16:00"), (5, "20:30", "23:30"),
        (6, "13:00", "16:00"),
    }


def test_turno_de_21_termina_a_2245_y_grupos_de_nueve_se_derivan(monkeypatch):
    configure_restaurant(replace(get_restaurant_config(), reservation_duration_minutes=105))
    monkeypatch.setattr("alchify.config.Config.ASSISTANT_MAX_PARTY_SIZE", 9)

    assert PostgresRepository().calcular_hora_fin(datetime(2026, 9, 25, 21, 0)) == datetime(2026, 9, 25, 22, 45)
    assert grupo_supera_limite_asistente(8) is False
    assert grupo_supera_limite_asistente(9) is True


def test_contexto_fija_2245_y_no_inventa_alergenos():
    horario = (ASSETS_ROOT / "context" / "horario.md").read_text(encoding="utf-8")
    restaurante = (ASSETS_ROOT / "context" / "ronda14.md").read_text(encoding="utf-8")
    carta = (ASSETS_ROOT / "context" / "carta.md").read_text(encoding="utf-8")

    assert "22:45" in horario and "23:00" in horario
    assert "contradic" not in restaurante.lower()
    assert "no se debe deducir" in carta.lower()
    assert "seco de angus con tacu tacu" in carta.lower()


def test_instrucciones_fijan_saludo_natural_y_nombre_corto():
    instructions = (ASSETS_ROOT / "instructions" / "restaurant.md").read_text(encoding="utf-8")

    for moment in ("Buenos días", "Buenas tardes", "Buenas noches"):
        assert f"{moment}. Gracias por llamar a Ronda 14. ¿En qué puedo ayudarte?" in instructions
    assert "llama siempre al restaurante «Ronda 14»" in instructions


def test_workflow_despliega_ronda14():
    workflow = (REPOSITORY_ROOT / ".github" / "workflows" / "deploy-backend.yml").read_text(encoding="utf-8")

    assert "- ronda14" in workflow
    assert "alchify-caprichos-salinas alchify-ronda14" in workflow
    assert "alchi-burger|caprichos-oviedo|caprichos-salinas|ronda14" in workflow
    assert '"MESSAGE_CHANNEL": "whatsapp"' in workflow
    assert '"WHATSAPP_ENABLED": "true"' in workflow
    assert '"WHATSAPP_CHATBOT_ENABLED": "true"' in workflow
    assert '"SMS_ENABLED": "false"' in workflow
    assert '"TWILIO_VALIDATE_SIGNATURES": "false"' in workflow
    assert "REMOVE_ENV_ARGS+=(--remove-env-vars=TWILIO_WHATSAPP_FROM_NUMBER)" in workflow
    assert "MESSAGE_CHANNEL=none,WHATSAPP_ENABLED=false,WHATSAPP_CHATBOT_ENABLED=false" in workflow


def test_plan_complete_de_ronda14(db_session):
    template = db_session.get(Restaurant, "alchi-burger")
    db_session.add(Restaurant(
        id="ronda14",
        name="Ronda 14",
        assistant_name="Alchi",
        timezone=template.timezone,
        language=template.language,
        reservation_duration_minutes=105,
        max_party_size=50,
        contact_email="alchify.ai@gmail.com",
        initial_greeting="Hola",
        reservation_farewell="Adiós",
        phone_reservation_farewell="Adiós",
        sms_reservation_template="{codigo}",
        sms_cancellation_message="{nombre}",
        whatsapp_reservation_template="{codigo}",
        active=True,
    ))
    db_session.flush()
    ensure_example_billing(db_session)
    db_session.commit()

    plan = BillingOverviewService().plan("ronda14")
    components = {item["code"]: item for item in plan["plan"]["components"]}

    assert plan["subscription"]["display_name"] == "Complete + Chatbot WhatsApp + SMS"
    assert plan["plan"]["monthly_fixed_amount"] == 169.97
    assert components["voice"]["included_units"] == 200
    assert components["whatsapp"]["included_units"] == 100
    assert components["whatsapp-ai"]["included_units"] == 200
    assert components["sms"]["included_units"] == 100
