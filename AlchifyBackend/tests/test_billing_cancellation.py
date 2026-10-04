from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from fastapi.testclient import TestClient

from alchify.billing import cancellation
from alchify.billing.cancellation import cancellation_boundary, request_cancellation, deliver_operation
from alchify.billing.service import BillingOverviewService
from alchify.billing.runtime import BillingMeterService, BillingUsageService
from alchify.database.models import BillingSubscription, BillingSubscriptionRestaurant, Restaurant
from alchify.telephony.server import app


def current_member(session):
    return session.execute(select(BillingSubscriptionRestaurant).where(
        BillingSubscriptionRestaurant.restaurant_id == "alchi-burger",
        BillingSubscriptionRestaurant.left_at.is_(None))).scalar_one()


def test_local_boundary_uses_month_end_and_restaurant_timezone():
    sub = SimpleNamespace(payment_provider="local", starts_on=date(2026, 1, 31), billing_interval_months=1)
    assert cancellation_boundary(sub, "Europe/Madrid", datetime(2026, 2, 15, tzinfo=timezone.utc)) == datetime(2026, 2, 27, 23, tzinfo=timezone.utc)
    sub.starts_on = date(2026, 3, 1)
    assert cancellation_boundary(sub, "Europe/Madrid", datetime(2026, 3, 15, tzinfo=timezone.utc)) == datetime(2026, 3, 31, 22, tzinfo=timezone.utc)


def test_stripe_boundary_is_exact_provider_timestamp():
    end = datetime(2026, 11, 1, 17, 22, tzinfo=timezone.utc)
    sub = SimpleNamespace(payment_provider="stripe", period_end=end)
    assert cancellation_boundary(sub, "Europe/Madrid", datetime.now(timezone.utc)) == end


def test_customer_cancellation_is_idempotent_and_preserves_access_until_boundary(db_session):
    member = current_member(db_session)
    first = request_cancellation("alchi-burger", "1", "alchiburger")
    second = request_cancellation("alchi-burger", "1", "alchiburger")
    assert first == second
    db_session.refresh(member)
    assert member.left_at is None
    overview = BillingOverviewService()
    before = overview._load("alchi-burger", first["effective_at"] - timedelta(microseconds=1))
    after = overview._load("alchi-burger", first["effective_at"])
    assert before["status"] == "cancellation_scheduled"
    assert after["status"] == "cancelled"
    assert after["cycle_start"] == before["cycle_start"]
    assert overview.plan("alchi-burger")["subscription"]["next_charge_on"] is None
    audits = db_session.scalar(text("SELECT count(*) FROM admin_audit_log WHERE action='membership.cancellation_requested' AND entity_id=:id"), {"id": str(member.id)})
    assert audits >= 1


def test_pool_cancellation_only_affects_authenticated_restaurant(db_session):
    member = current_member(db_session)
    original = db_session.get(Restaurant, "alchi-burger")
    other = Restaurant(**{column.name: getattr(original, column.name) for column in Restaurant.__table__.columns if column.name != "id"})
    other.id = f"other-billing-{uuid4().hex[:16]}"
    other.name = "Otra sede"
    db_session.add(other)
    db_session.flush()
    second = BillingSubscriptionRestaurant(subscription_id=member.subscription_id, restaurant_id=other.id)
    db_session.add(second)
    db_session.commit()
    request_cancellation("alchi-burger", "1", "alchiburger")
    db_session.refresh(second)
    sub = db_session.get(BillingSubscription, member.subscription_id)
    db_session.refresh(sub)
    assert second.cancellation_effective_at is None
    assert sub.cancellation_effective_at is None
    assert sub.active is True
    assert BillingOverviewService().plan(other.id)["subscription"]["status"] == "active"


def test_last_stripe_member_queues_operation_when_bridge_unavailable(db_session, monkeypatch):
    member = current_member(db_session)
    sub = db_session.get(BillingSubscription, member.subscription_id)
    sub.payment_provider = "stripe"
    sub.period_start = datetime.now(timezone.utc) - timedelta(days=1)
    sub.period_end = datetime.now(timezone.utc) + timedelta(days=20)
    db_session.commit()
    monkeypatch.setattr(cancellation, "deliver_operation", lambda _id: False)
    first = request_cancellation("alchi-burger", "1", "alchiburger")
    second = request_cancellation("alchi-burger", "1", "alchiburger")
    assert first["status"] == "pending_sync"
    assert first["operation_id"] == second["operation_id"]
    assert db_session.scalar(text("SELECT count(*) FROM billing_payment_operations WHERE subscription_id=:id"), {"id": sub.id}) == 1
    assert first["effective_at"] == sub.period_end


def test_usage_is_not_assigned_after_cancellation_but_late_prior_usage_is_preserved(db_session):
    member = current_member(db_session)
    now = datetime.now(timezone.utc)
    member.joined_at = now - timedelta(days=2)
    member.cancellation_requested_at = now - timedelta(days=1)
    member.cancellation_effective_at = now - timedelta(hours=1)
    db_session.commit()
    assert BillingMeterService().resolve("sms").meter_code is None
    assert BillingUsageService().record_capability("sms", reference="after-cancellation", source="twilio-sms", occurred_at=now) is False
    assert BillingUsageService().record_capability("sms", reference="late-before-cancellation", source="twilio-sms", occurred_at=now - timedelta(hours=2)) is True


def test_bearer_auth_is_required_for_customer_cancellation():
    response = TestClient(app).post("/api/v1/cuenta/plan/cancelacion")
    assert response.status_code == 401


def test_bridge_never_sends_to_an_untrusted_plain_http_endpoint(monkeypatch):
    monkeypatch.setenv("BILLING_ADMIN_URL", "http://example.com")
    monkeypatch.setenv("BILLING_BRIDGE_SECRET", "test")
    assert deliver_operation("00000000-0000-0000-0000-000000000000") is False
