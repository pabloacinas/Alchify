"""Durable reservation ownership for a Twilio call."""

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert

from alchify.database.models import ReservationProviderOperation, VoiceCallBooking


bookings = VoiceCallBooking.__table__


def _key(restaurant_id, call_sid):
    return (bookings.c.restaurant_id == restaurant_id, bookings.c.call_sid == call_sid)


def get(session, restaurant_id, call_sid):
    row = session.execute(select(bookings.c.result).where(*_key(restaurant_id, call_sid))).first()
    if row is None:
        return None
    result = row.result or {"uncertain": True}
    if result.get("uncertain") and result.get("operation_key"):
        operation = session.scalar(select(ReservationProviderOperation).where(
            ReservationProviderOperation.restaurant_id == restaurant_id,
            ReservationProviderOperation.provider == result["provider"],
            ReservationProviderOperation.operation_key == result["operation_key"],
            ReservationProviderOperation.status == "succeeded",
        ))
        if operation and operation.result and operation.result.get("ok"):
            return external_reference(operation.result)
    return result


def external_reference(result):
    return {
        key: result[key] for key in ("reserva_id", "codigo_confirmacion", "provider", "external_id")
        if result.get(key) is not None
    }


def claim(session, restaurant_id, call_sid, *, result=None):
    return session.execute(
        insert(bookings).values(restaurant_id=restaurant_id, call_sid=call_sid, result=result)
        .on_conflict_do_nothing(index_elements=["restaurant_id", "call_sid"])
        .returning(bookings.c.call_sid)
    ).scalar_one_or_none() is not None


def finish(session, restaurant_id, call_sid, result):
    session.execute(update(bookings).where(*_key(restaurant_id, call_sid)).values(result=result))


def release(session, restaurant_id, call_sid):
    session.execute(delete(bookings).where(*_key(restaurant_id, call_sid)))
