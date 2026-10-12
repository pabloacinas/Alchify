"""Live, tenant-scoped reservation approval policy."""
import json

from sqlalchemy import select, text
from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant
from alchify.reservations.domain import ReservationDomainError


def confirmation_required(session=None) -> bool:
    if not Config.DATABASE_URL:
        return Config.RESERVATIONS_REQUIRE_CONFIRMATION
    query = select(Restaurant.reservations_require_confirmation).where(Restaurant.id == Config.RESTAURANT_ID)
    if session is not None:
        value = session.scalar(query)
    else:
        with get_db_session() as own_session:
            value = own_session.scalar(query)
    return Config.RESERVATIONS_REQUIRE_CONFIRMATION if value is None else value


def update_confirmation(required: bool, expected: bool, username: str) -> dict:
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()).scalar_one()
        before = Config.RESERVATIONS_REQUIRE_CONFIRMATION if row.reservations_require_confirmation is None else row.reservations_require_confirmation
        if before != expected:
            raise ReservationDomainError("configuracion_cambiada", "La configuración ha cambiado. Recarga y vuelve a intentarlo.")
        changed = row.reservations_require_confirmation != required
        row.reservations_require_confirmation = required
        if changed:
            session.execute(text("""INSERT INTO admin_audit_log
                (username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot)
                VALUES (:username, 'reservation_confirmation.updated', 'restaurant', :restaurant, :restaurant, CAST(:before AS jsonb), CAST(:after AS jsonb))"""), {
                "username": username, "restaurant": Config.RESTAURANT_ID,
                "before": json.dumps({"required": before}), "after": json.dumps({"required": required}),
            })
    return {"required": required}
