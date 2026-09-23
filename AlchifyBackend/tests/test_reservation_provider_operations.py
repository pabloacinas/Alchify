"""Persistencia real del registro de operaciones externas."""

from uuid import uuid4

from sqlalchemy import func, select

from alchify.database.engine import get_db_session
from alchify.database.models import ExternalReservationReference, Reserva, ReservationProviderOperation
from alchify.reservations.providers.operations import ProviderOperationStore


def test_operation_claim_is_unique_and_keeps_tenant_reference(db_session):
    key = f"pytest-{uuid4().hex}"
    external_id = f"external-{uuid4().hex}"
    store = ProviderOperationStore()
    command = {"fecha": "2030-10-01", "hora": "21:00", "personas": 2}

    first = store.claim("covermanager", key, "create", command)
    repeated_before_result = store.claim("covermanager", key, "create", command)
    assert first.execute is True
    assert repeated_before_result.execute is False
    assert repeated_before_result.status == "pending"

    store.finish(
        "covermanager", key, status="succeeded",
        result={"ok": True, "external_id": external_id},
        external_id=external_id, public_code="GuestRef-A",
    )
    repeated_after_result = store.claim("covermanager", key, "create", command)
    assert repeated_after_result.execute is False
    assert repeated_after_result.result == {"ok": True, "external_id": external_id}

    with get_db_session() as session:
        reference = session.scalar(select(ExternalReservationReference).where(
            ExternalReservationReference.external_id == external_id,
        ))
        operation = session.scalar(select(ReservationProviderOperation).where(
            ReservationProviderOperation.operation_key == key,
        ))
        assert reference.restaurant_id == operation.restaurant_id
        assert reference.provider == operation.provider
        assert operation.external_id == external_id
        assert session.scalar(select(func.count()).select_from(Reserva)) == 0
