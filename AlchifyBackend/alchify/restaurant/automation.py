"""Live tenant-specific assistant booking limits; NULL inherits service env."""
import json
from sqlalchemy import select, text
from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Restaurant
from alchify.reservations.domain import ReservationDomainError


def effective_policy(row=None):
    def value(name, fallback):
        result = getattr(row, name, None)
        return fallback if result is None else result
    threshold = Config.ASSISTANT_MAX_PARTY_SIZE
    minutes = value("booking_notice_minutes", Config.MIN_BOOKING_NOTICE_MINUTES)
    return {"max_people": value("assistant_max_people", max(0, threshold - 1)),
            "notice_enabled": value("booking_notice_enabled", minutes > 0),
            "notice_minutes": minutes}


def automation_policy():
    if not Config.DATABASE_URL:
        return effective_policy()
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)).scalar_one()
        return effective_policy(row)


def assistant_group_threshold():
    maximum = automation_policy()["max_people"]
    # Preserve legacy env threshold=1 (no groups allowed).
    if maximum == 0 and Config.ASSISTANT_MAX_PARTY_SIZE == 1:
        if not Config.DATABASE_URL:
            return 1
        with get_db_session() as session:
            override = session.scalar(select(Restaurant.assistant_max_people).where(Restaurant.id == Config.RESTAURANT_ID))
        if override is None:
            return 1
    return maximum + 1 if maximum else 0


def booking_notice_minutes():
    policy = automation_policy()
    return policy["notice_minutes"] if policy["notice_enabled"] else 0


def update_automation(values, expected, username):
    with get_db_session() as session:
        row = session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()).scalar_one()
        before = effective_policy(row)
        if before != expected:
            raise ReservationDomainError("configuracion_cambiada", "La configuración ha cambiado. Recarga y vuelve a intentarlo.")
        row.assistant_max_people = values["max_people"]
        row.booking_notice_enabled = values["notice_enabled"]
        row.booking_notice_minutes = values["notice_minutes"]
        session.execute(text("""INSERT INTO admin_audit_log
            (username_snapshot, action, entity_type, entity_id, restaurant_id, before_snapshot, after_snapshot)
            VALUES (:username, 'reservation_automation.updated', 'restaurant', :restaurant, :restaurant, CAST(:before AS jsonb), CAST(:after AS jsonb))"""), {
            "username": username, "restaurant": Config.RESTAURANT_ID,
            "before": json.dumps(before), "after": json.dumps(values)})
    return values
