"""Audited, tenant-scoped transition from deployment duration to PostgreSQL."""

import json
from uuid import UUID

from sqlalchemy import select, text

from alchify.config import Config
from alchify.database.models import Restaurant


def transfer_duration(session, *, minutes: int, batch_id: str, operator: str, source_revision: str, apply: bool = False):
    UUID(batch_id)
    if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= 1440:
        raise ValueError("La duración debe ser un entero entre 1 y 1440 minutos.")
    if not operator.strip() or len(operator) > 80 or not source_revision:
        raise ValueError("La operación necesita un operador y una revisión de origen.")
    row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()).scalar_one()
    before = {"reservation_duration_minutes": row.reservation_duration_minutes}
    after = {"reservation_duration_minutes": minutes}
    changed = before != after
    if apply and changed:
        row.reservation_duration_minutes = minutes
        session.flush()
        session.execute(text("""
            INSERT INTO admin_audit_log
              (batch_id, username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot, metadata)
            VALUES (:batch, :operator, 'restaurant.duration_transferred', 'restaurant', :restaurant, :restaurant,
                    CAST(:before AS jsonb), CAST(:after AS jsonb), CAST(:metadata AS jsonb))
        """), {"batch": batch_id, "operator": operator, "restaurant": Config.RESTAURANT_ID,
               "before": json.dumps(before), "after": json.dumps(after),
               "metadata": json.dumps({"source": "cloud_run_environment", "source_revision": source_revision,
                                       "operator_kind": "user_authorized_operations"})})
    return {"restaurant_id": Config.RESTAURANT_ID, "batch_id": batch_id, "before": before,
            "after": after, "changed": changed, "applied": apply}
