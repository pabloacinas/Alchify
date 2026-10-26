from sqlalchemy import select
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import Clinic


def assistant_group_threshold():
    return 0


def booking_notice_minutes():
    with get_db_session() as db:
        c = db.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID))
        if c.booking_notice_enabled is False:
            return 0
        return (
            c.booking_notice_minutes
            if c.booking_notice_minutes is not None
            else Config.MIN_BOOKING_NOTICE_MINUTES
        )
