import json, os, sys
from pathlib import Path
from datetime import time
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alchify_clinics.config import Config
from alchify_clinics.database.models import (
    Clinic,
    ClinicResource,
    ClinicSchedulePeriod,
    AppUser,
)
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.auth.security import hash_password


def bootstrap():
    username = os.environ.get("INITIAL_APP_USERNAME", "").strip()
    password = os.environ.get("INITIAL_APP_PASSWORD", "")
    if not username or len(password) < 10:
        raise RuntimeError(
            "INITIAL_APP_USERNAME and INITIAL_APP_PASSWORD (10+ characters) required"
        )
    with get_db_session() as db:
        c = db.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID))
        if c is None:
            c = Clinic(
                id=Config.CLINIC_ID,
                name="Clínica Demo",
                assistant_name="Alchi",
                timezone="Europe/Madrid",
                language="es-ES",
                appointment_duration_minutes=30,
                contact_email="demo@example.invalid",
                initial_greeting="Hola, soy Alchi, el asistente de Clínica Demo.",
                appointment_farewell="Cita confirmada.",
                phone_appointment_farewell="¿Puedo ayudarte con algo más?",
                sms_appointment_template="Cita: {nombre}, {fecha} a las {hora}. Código {codigo}.",
                sms_cancellation_message="Cita de {nombre} cancelada.",
                whatsapp_appointment_template="Tu cita está confirmada, {nombre}: {fecha} a las {hora}. Código {codigo}.",
                active=True,
            )
            db.add(c)
            db.flush()
            for day in range(5):
                for kind in ("opening", "appointments"):
                    for start, end in [("09:00", "14:00"), ("16:00", "19:00")]:
                        db.add(
                            ClinicSchedulePeriod(
                                clinic_id=c.id,
                                weekday=day,
                                period_type=kind,
                                start_time=time.fromisoformat(start),
                                end_time=time.fromisoformat(end),
                            )
                        )
            for kind, path in [
                ("system_prompt", "prompts/system.md"),
                ("context_document", "context/clinica.md"),
            ]:
                db.add(
                    ClinicResource(
                        clinic_id=c.id,
                        resource_type=kind,
                        object_path=path,
                        required=True,
                        enabled=True,
                    )
                )
        from scripts.configure_pricing import apply_pricing

        apply_pricing(
            json.loads(
                (
                    Path(__file__).resolve().parents[1]
                    / "examples/pricing.reference.json"
                ).read_text(encoding="utf-8")
            ),
            db,
        )
        if not db.scalar(
            select(AppUser).where(
                AppUser.clinic_id == c.id, AppUser.username == username
            )
        ):
            db.add(
                AppUser(
                    clinic_id=c.id,
                    username=username,
                    password_hash=hash_password(password),
                    active=True,
                )
            )
    print("Clinic and initial user ready; existing data preserved")


if __name__ == "__main__":
    bootstrap()
