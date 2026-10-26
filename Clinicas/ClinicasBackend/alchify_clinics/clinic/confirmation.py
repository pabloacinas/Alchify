"""Live, tenant-scoped appointment approval policy."""
import json

from sqlalchemy import select, text
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import Clinic
from alchify_clinics.appointments.domain import AppointmentDomainError


def confirmation_required(session=None) -> bool:
    if not Config.DATABASE_URL:
        return Config.APPOINTMENTS_REQUIRE_CONFIRMATION
    query = select(Clinic.appointments_require_confirmation).where(
        Clinic.id == Config.CLINIC_ID
    )
    if session is not None:
        value = session.scalar(query)
    else:
        with get_db_session() as own_session:
            value = own_session.scalar(query)
    return Config.APPOINTMENTS_REQUIRE_CONFIRMATION if value is None else value


def update_confirmation(required: bool, expected: bool, username: str) -> dict:
    with get_db_session() as session:
        row = session.execute(
            select(Clinic).where(Clinic.id == Config.CLINIC_ID).with_for_update()
        ).scalar_one()
        before = (
            Config.APPOINTMENTS_REQUIRE_CONFIRMATION
            if row.appointments_require_confirmation is None
            else row.appointments_require_confirmation
        )
        if before != expected:
            raise AppointmentDomainError(
                "configuracion_cambiada",
                "La configuración ha cambiado. Recarga y vuelve a intentarlo.",
            )
        changed = row.appointments_require_confirmation != required
        row.appointments_require_confirmation = required
        if changed:
            session.execute(
                text(
                    """INSERT INTO admin_audit_log
                (username_snapshot, action, entity_type, entity_id, clinic_id, before_snapshot, after_snapshot)
                VALUES (:username, 'appointment_confirmation.updated', 'clinic', :clinic, :clinic, CAST(:before AS jsonb), CAST(:after AS jsonb))"""
                ),
                {
                    "username": username,
                    "clinic": Config.CLINIC_ID,
                    "before": json.dumps({"required": before}),
                    "after": json.dumps({"required": required}),
                },
            )
    return {"required": required}
