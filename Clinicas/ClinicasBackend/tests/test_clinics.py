from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import asyncio, json
import pytest
from fastapi.testclient import TestClient
from alchify_clinics.config import Config
from alchify_clinics.appointments.service import ServicioCitasReal, local_instant
from alchify_clinics.appointments.domain import AppointmentDomainError
from alchify_clinics.voice.live.orchestrator import LiveTurnOrchestrator


def day():
    d = datetime.now(timezone.utc).date() + timedelta(days=7)
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d.isoformat()


def data():
    return {
        "nombre": "Paciente Demo",
        "telefono": "600000001",
        "fecha": day(),
        "hora": "10:00",
    }


def test_clinical_schema_has_no_restaurant_inventory():
    from alchify_clinics.database.models import Base

    assert not {"mesas", "ubicaciones", "reservas", "reservas_mesas"} & set(
        Base.metadata.tables
    )
    assert not {"personas", "ubicacion_id", "mesa_pk"} & set(
        Base.metadata.tables["citas"].columns.keys()
    )


def test_dst_rejected():
    for hour in ["2027-03-28T02:30", "2027-10-31T02:30"]:
        with pytest.raises(AppointmentDomainError):
            local_instant(*hour.split("T"), "Europe/Madrid")


def test_migration_bootstrap_runtime_and_auth(db):
    from scripts.bootstrap_clinic import bootstrap
    from alchify_clinics.clinic.runtime import get_clinic_config

    bootstrap()
    assert get_clinic_config().appointment_duration_minutes == 30
    from alchify_clinics.telephony.server import app

    with TestClient(app) as client:
        assert client.get("/health/ready").status_code == 200
        assert client.get("/api/v1/citas").status_code == 401
        token = client.post(
            "/api/v1/auth/login",
            json={
                "username": "clinic-test",
                "password": "clinic-test-password",
                "client_type": "native",
            },
        )
        assert token.status_code == 200, token.text
        headers = {
            "Authorization": "Bearer " + token.json()["access_token"],
            "Idempotency-Key": "api-test",
        }
        r = client.post("/api/v1/citas", json=data(), headers=headers)
        assert r.status_code == 201, r.text
        assert (
            client.get("/api/v1/citas", headers=headers).json()[0]["nombre"]
            == "Paciente Demo"
        )
        assert client.get("/api/v1/ajustes", headers=headers).status_code == 200
        assert client.get("/api/v1/notificaciones", headers=headers).status_code == 200
        assert (
            client.get("/api/v1/cuenta/consumo", headers=headers).json()["code"]
            == "plan_no_configurado"
        )
        assert client.get("/api/v1/documentos", headers=headers).status_code == 200
        assert client.get("/api/v1/analitica", headers=headers).json()["citas"] == {
            "confirmada": 1
        }


def test_idempotence_and_overlap(db):
    s = ServicioCitasReal()
    first = s.mutate("crear", data(), operation_key="one")
    assert s.mutate("crear", data(), operation_key="one") == first
    with pytest.raises(AppointmentDomainError, match="ocupado"):
        s.mutate("crear", data(), operation_key="two")
    adjacent = {**data(), "hora": "10:30"}
    s.mutate("crear", adjacent, operation_key="three")
    s.mutate("cancelar", {"id": first["cita_id"], "version": 1}, operation_key="cancel")
    s.mutate("crear", data(), operation_key="four")


def test_concurrent_voice_and_whatsapp_single_slot(db):
    def book(origin):
        try:
            return ServicioCitasReal().mutate(
                "crear", data(), operation_key=origin, origin=origin
            )["exito"]
        except AppointmentDomainError:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(book, ["voz", "whatsapp"])) == 1


def test_phone_and_tenant_isolation(db):
    from sqlalchemy import select
    from alchify_clinics.database.models import Clinic, Cita

    first = ServicioCitasReal().mutate("crear", data(), operation_key="phone")
    with pytest.raises(AppointmentDomainError):
        ServicioCitasReal().mutate(
            "cancelar",
            {"id": first["cita_id"], "version": 1},
            operation_key="other-phone",
            telephone="600000002",
        )
    assert ServicioCitasReal().list("600000002") == []
    with db() as session:
        session.add(
            Cita(
                clinic_id="foreign",
                nombre="other",
                telefono="600000002",
                inicio=datetime.now(timezone.utc),
                fin=datetime.now(timezone.utc) + timedelta(minutes=30),
                codigo_confirmacion="foreign",
            )
        )
        with pytest.raises(ValueError):
            session.flush()
        session.rollback()


def test_proposal_requires_next_turn_and_phone(db):
    runner = LiveTurnOrchestrator(telefono_llamante="600000001")
    runner.registrar_turno_cliente("Quiero cita")
    proposal = runner.run("preparar_cita", data())
    args = {"propuesta_id": proposal["propuesta_id"], "confirmacion": "si"}
    assert runner.run("confirmar_cita", args).get("exito") is not True
    assert ServicioCitasReal().list() == []
    runner.registrar_turno_asistente("Resumen de la cita: ¿confirmas?")
    runner.registrar_turno_cliente("Sí")
    assert runner.run("confirmar_cita", args)["exito"]
    assert len(ServicioCitasReal().list()) == 1


def test_catalog_covers_runtime_keys():
    import ast
    from pathlib import Path
    from alchify_clinics.environment_catalog import CATALOG, complete_environment

    source = Path(__file__).resolve().parents[1] / "alchify_clinics/config.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    names = {
        n.args[0].value
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id in ("_setting", "_integer", "_boolean")
        and n.args
        and isinstance(n.args[0], ast.Constant)
    }
    assert names - {"PORT"} <= {v["name"] for v in CATALOG}
    values = {
        "LIVE_RESPONSE_TIMEOUT_SECONDS": "",
        "SMS_ENABLED": "false",
        "MIN_BOOKING_NOTICE_MINUTES": "0",
    }
    assert all(complete_environment(values)[k] == v for k, v in values.items())
    assert complete_environment(complete_environment(values)) == complete_environment(
        values
    )


def test_idempotency_key_cannot_mean_another_operation(db):
    service = ServicioCitasReal()
    first = service.mutate("crear", data(), operation_key="same-key")
    with pytest.raises(AppointmentDomainError, match="otros datos"):
        service.mutate(
            "cancelar", {"id": first["cita_id"], "version": 1}, operation_key="same-key"
        )
    assert service.list()[0]["estado"] == "confirmada"


def test_closed_exception_and_full_duration(db):
    from sqlalchemy import select
    from alchify_clinics.database.models import ClinicScheduleException

    service = ServicioCitasReal()
    with pytest.raises(AppointmentDomainError):
        service.mutate("crear", {**data(), "hora": "13:45"}, operation_key="closing")
    with db() as session:
        session.add(
            ClinicScheduleException(
                clinic_id=Config.CLINIC_ID,
                service_date=datetime.fromisoformat(day()).date(),
                period_type="appointments",
                closed=True,
            )
        )
    assert service.availability(day())["horas"] == []


def test_failed_message_keeps_cita_and_retry(db, monkeypatch):
    from sqlalchemy import select
    from alchify_clinics.database.models import MessageDelivery, AuditLog
    from alchify_clinics.messaging import service as messages

    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(
        messages,
        "enviar_comprobante_cita_async",
        lambda *a, **k: {"ok": False, "error": "temporary", "permanent": False},
    )
    result = ServicioCitasReal(actor="staff-test").mutate(
        "crear", data(), operation_key="delivery-error"
    )
    assert result["exito"] and ServicioCitasReal().list()[0]["estado"] == "confirmada"
    with db() as session:
        delivery = session.scalar(select(MessageDelivery))
        assert delivery.status == "retry"
        assert session.scalar(select(AuditLog)).username_snapshot == "staff-test"


def test_approval_flow_and_version_conflict(db, monkeypatch):
    monkeypatch.setattr(Config, "APPOINTMENTS_REQUIRE_CONFIRMATION", True)
    service = ServicioCitasReal()
    pending = service.mutate("crear", data(), operation_key="pending", origin="voz")
    assert pending["estado"] == "pendiente"
    accepted = service.mutate(
        "aceptar",
        {"id": pending["cita_id"], "version": 1, "fecha": day(), "hora": "10:00"},
        operation_key="accept",
    )
    assert accepted["estado"] == "confirmada"
    with pytest.raises(AppointmentDomainError, match="cambiado"):
        service.mutate(
            "modificar",
            {"id": pending["cita_id"], "version": 1, "fecha": day(), "hora": "11:00"},
            operation_key="stale",
        )


def test_whatsapp_persistent_proposal_and_duplicate(db):
    from google.genai import types
    from sqlalchemy import select
    from alchify_clinics.database.models import WhatsAppChatSession
    from alchify_clinics.whatsapp_chatbot import WhatsAppChatbotService

    def answer(name=None, args=None, text=None):
        call = SimpleNamespace(name=name, args=args or {}) if name else None
        return SimpleNamespace(
            function_calls=[call] if call else [],
            text=text,
            candidates=[
                SimpleNamespace(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_function_call(name=name, args=args or {})
                        ],
                    )
                )
            ]
            if call
            else [],
        )

    responses = [
        answer("preparar_cita", data()),
        answer(text="Cita el día indicado a las diez, para Paciente Demo. ¿Confirmas?"),
    ]
    fake = SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **k: responses.pop(0))
    )
    service = WhatsAppChatbotService(client=fake)
    first = service.process_message(
        phone="whatsapp:+34600000001", body="Quiero una cita", message_sid="SM-first"
    )
    assert not first["duplicate"] and ServicioCitasReal().list() == []
    with db() as session:
        chat = session.scalar(select(WhatsAppChatSession))
        proposal = chat.state["proposal"]
        assert proposal["presented"]
        assert "_processing" not in chat.state
    responses.extend(
        [
            answer(
                "confirmar_cita", {"propuesta_id": proposal["id"], "confirmacion": "si"}
            ),
            answer(text="Tu cita ha quedado confirmada."),
        ]
    )
    second = service.process_message(
        phone="whatsapp:+34600000001", body="Sí, confirmo", message_sid="SM-second"
    )
    assert not second["duplicate"] and len(ServicioCitasReal().list()) == 1
    assert service.process_message(
        phone="whatsapp:+34600000001", body="Sí, confirmo", message_sid="SM-second"
    )["duplicate"]


def test_plan_consumption_and_local_cancellation(db):
    from pathlib import Path
    from scripts.configure_plan import apply_plan
    from alchify_clinics.billing.runtime import BillingUsageService
    from alchify_clinics.billing.service import BillingOverviewService
    from alchify_clinics.billing.cancellation import request_cancellation

    definition = json.loads(
        (Path(__file__).resolve().parents[1] / "examples/plan.example.json").read_text(
            encoding="utf-8"
        )
    )
    apply_plan(definition)
    apply_plan(definition)
    assert BillingUsageService().record_capability(
        "sms", reference="test-sms", source="test"
    )
    assert not BillingUsageService().record_capability(
        "sms", reference="test-sms", source="test"
    )
    assert BillingOverviewService().consumption(Config.CLINIC_ID)
    assert request_cancellation(Config.CLINIC_ID, "1", "clinic-test")["status"]


def test_real_clinical_proposal_compatible_with_live_audio_policy(db):
    from alchify_clinics.voice.live.response_policy import correction_after_tool_failure

    runner = LiveTurnOrchestrator(telefono_llamante="600000001")
    runner.registrar_turno_cliente("Una cita")
    proposal = runner.run("preparar_cita", data())
    assert correction_after_tool_failure("preparar_cita", proposal) is None
    args = {"propuesta_id": proposal["propuesta_id"], "confirmacion": "si"}
    runner.registrar_turno_cliente("Sí")
    assert runner.run("confirmar_cita", args)["estado"] == "propuesta_no_presentada"
    runner.registrar_turno_asistente("Tu cita: día y hora indicados. ¿Confirmas?")
    runner.registrar_turno_cliente("No")
    assert (
        runner.run("confirmar_cita", {**args, "confirmacion": "no"})["estado"]
        == "confirmacion_rechazada"
    )
    assert ServicioCitasReal().list() == []


def test_signed_webhooks_and_production_validation(db, monkeypatch):
    from alchify_clinics.telephony.server import app

    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "test-only-token")
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", True)
    with TestClient(app) as client:
        assert client.post("/voice", data={"From": "+34600000001"}).status_code == 403
    monkeypatch.setattr(Config, "APP_ENV", "production")
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", False)
    with pytest.raises(RuntimeError):
        Config.validate_runtime()


def test_deployment_ownership_rejects_restaurant_and_wrong_database():
    from scripts.complete_cloud_run_environment import extract

    def service(values):
        return {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "env": [
                                    {"name": k, "value": v} for k, v in values.items()
                                ]
                            }
                        ]
                    }
                }
            }
        }

    with pytest.raises(ValueError):
        extract(
            service(
                {
                    "APP_ENV": "production",
                    "RESTAURANT_ID": "alchi-burger",
                    "DB_NAME": "alchify",
                }
            )
        )
    with pytest.raises(ValueError):
        extract(
            service(
                {"APP_ENV": "production", "CLINIC_ID": "demo", "DB_NAME": "alchify"}
            )
        )
    result = extract(
        service(
            {
                "APP_ENV": "production",
                "CLINIC_ID": "demo",
                "DB_NAME": "alchify_clinics",
                "DB_USER": "alchify_clinics_runtime",
                "CLINIC_ASSETS_BUCKET": "alchify-clinics-demo-assets",
                "LIVE_RESPONSE_TIMEOUT_SECONDS": "",
            }
        )
    )
    assert result["LIVE_RESPONSE_TIMEOUT_SECONDS"] == ""


def test_reference_profile_blank_values_keep_runtime_fallback(monkeypatch):
    import importlib.util
    import dotenv
    from pathlib import Path
    from dotenv import dotenv_values

    root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: None)
    for key, value in dotenv_values(root / ".env.example").items():
        monkeypatch.setenv(key, value or "")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC-test-placeholder")
    spec = importlib.util.spec_from_file_location(
        "isolated_clinic_config", root / "alchify_clinics/config.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.Config.MAX_TOKENS == 800
    assert module.Config.LIVE_VOICE_NAME == "Leda"
    assert module.Config.LIVE_RESPONSE_TIMEOUT_SECONDS == 14
    assert module.Config.TWILIO_VOICE_ACCOUNT_SID == "AC-test-placeholder"
    assert module.Config.TELEFONIA_PUBLIC_HOST == ""
    assert module.Config.TRANSFER_CALLER_ID == ""


def test_tool_arguments_and_transfer_require_explicit_confirmation(monkeypatch):
    runner = LiveTurnOrchestrator(telefono_llamante="600000001")
    assert runner.run("preparar_cita", {})["datos_faltantes"] == [
        "fecha",
        "hora",
        "nombre",
    ]
    assert (
        runner.run("preparar_cancelacion", {"id": "1"})["error"]
        == "argumentos_invalidos"
    )
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", True)
    runner.registrar_turno_cliente("Quiero recepción")
    runner.run("solicitar_confirmacion_transferencia", {})
    runner.registrar_turno_cliente("Otra pregunta")
    assert runner.run("transferir_a_recepcion", {})["exito"] is False
    assert runner.run("transferir_a_recepcion", {"confirmacion": "si"})["exito"]


def test_invalid_date_is_not_reported_as_no_availability(db):
    service = ServicioCitasReal()
    for value in ("not-a-date", "2000-01-01"):
        with pytest.raises(AppointmentDomainError):
            service.availability(value)


def test_orm_reads_exclude_another_clinic_in_same_database(db):
    from sqlalchemy import select, insert
    from alchify_clinics.database.models import Clinic, Cita

    service = ServicioCitasReal()
    service.mutate("crear", data(), operation_key="own-clinic")
    with db() as session:
        own = session.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID))
        values = {
            column.name: getattr(own, column.name)
            for column in Clinic.__table__.columns
        }
        values.update(id="foreign-clinic", name="Foreign clinic")
        # Core inserts deliberately emulate another service, bypassing ORM write guards only in this fixture.
        session.execute(insert(Clinic.__table__).values(**values))
        start = datetime.now(timezone.utc) + timedelta(days=10)
        session.execute(
            insert(Cita.__table__).values(
                clinic_id="foreign-clinic",
                nombre="Foreign patient",
                telefono="600000002",
                inicio=start,
                fin=start + timedelta(minutes=30),
                estado="confirmada",
                codigo_confirmacion="FOREIGN",
                version=1,
                origen="aplicacion",
            )
        )
    with db() as session:
        assert [r.nombre for r in session.scalars(select(Cita))] == ["Paciente Demo"]
        assert [r.id for r in session.scalars(select(Clinic))] == [Config.CLINIC_ID]
    assert service.list("600000002") == []
