"""Tenant-scoped cancellation, with durable delivery to the payment owner."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time as clock
from datetime import datetime, time, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select, text

from alchify_clinics.billing.service import current_cycle
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    BillingSubscription,
    BillingSubscriptionClinic,
    Clinic,
)
from alchify_clinics.appointments.domain import AppointmentDomainError


def cancellation_boundary(subscription, timezone_name: str, now: datetime) -> datetime:
    if subscription.payment_provider == "stripe":
        if not subscription.period_end:
            raise AppointmentDomainError(
                "estado_no_modificable",
                "La contratación aún no tiene un periodo confirmado.",
            )
        return subscription.period_end
    zone = ZoneInfo(timezone_name)
    _, end = current_cycle(
        subscription.starts_on,
        subscription.billing_interval_months,
        now.astimezone(zone).date(),
    )
    return datetime.combine(end, time.min, zone).astimezone(timezone.utc)


def request_cancellation(clinic_id: str, subject: str, username: str) -> dict:
    now = datetime.now(timezone.utc)
    operation_id = None
    with get_db_session() as session:
        row = session.execute(
            select(BillingSubscription, BillingSubscriptionClinic, Clinic.timezone)
            .join(
                BillingSubscriptionClinic,
                BillingSubscriptionClinic.subscription_id == BillingSubscription.id,
            )
            .join(Clinic, Clinic.id == BillingSubscriptionClinic.clinic_id)
            .where(
                BillingSubscriptionClinic.clinic_id == clinic_id,
                BillingSubscriptionClinic.left_at.is_(None),
                BillingSubscription.active.is_(True),
            )
            .with_for_update(of=BillingSubscription)
            .execution_options(skip_tenant_scope=True)
        ).one_or_none()
        if row is None:
            raise AppointmentDomainError(
                "plan_no_configurado",
                "No hay una contratación vigente para dar de baja.",
            )
        subscription, member, zone = row
        end = member.cancellation_effective_at or subscription.cancellation_effective_at
        if end and end <= now:
            return {"effective_at": end, "status": "cancelled", "operation_id": None}
        if not member.cancellation_requested_at:
            end = end or cancellation_boundary(subscription, zone, now)
            member.cancellation_requested_at = now
            member.cancellation_effective_at = end
            subscription.updated_at = now
            session.flush()
            remaining = session.execute(
                select(BillingSubscriptionClinic.id).where(
                    BillingSubscriptionClinic.subscription_id == subscription.id,
                    BillingSubscriptionClinic.left_at.is_(None),
                    (
                        BillingSubscriptionClinic.cancellation_effective_at.is_(None)
                        | (BillingSubscriptionClinic.cancellation_effective_at > end)
                    ),
                )
            ).first()
            if remaining is None:
                subscription.cancellation_requested_at = now
                subscription.cancellation_effective_at = end
                if subscription.payment_provider == "stripe":
                    operation_id = str(uuid4())
                    session.execute(
                        text(
                            """INSERT INTO billing_payment_operations (id, subscription_id, kind, payload)
                        VALUES (:id, :subscription_id, 'cancel', CAST(:payload AS jsonb))"""
                        ),
                        {
                            "id": operation_id,
                            "subscription_id": subscription.id,
                            "payload": json.dumps(
                                {
                                    "mode": "period_end",
                                    "clinic_id": clinic_id,
                                    "subject": subject,
                                }
                            ),
                        },
                    )
            session.execute(
                text(
                    """INSERT INTO admin_audit_log
                (username_snapshot, action, entity_type, entity_id, clinic_id, before_snapshot, after_snapshot, metadata)
                VALUES (:username, 'membership.cancellation_requested', 'billing_membership', :id, :clinic,
                    CAST(:before AS jsonb), CAST(:after AS jsonb), CAST(:metadata AS jsonb))"""
                ),
                {
                    "username": username,
                    "id": str(member.id),
                    "clinic": clinic_id,
                    "before": json.dumps({"cancellation_effective_at": None}),
                    "after": json.dumps({"cancellation_effective_at": end.isoformat()}),
                    "metadata": json.dumps(
                        {
                            "actor_type": "clinic",
                            "subject": subject,
                            "operation_id": operation_id,
                        }
                    ),
                },
            )
        elif subscription.payment_provider == "stripe":
            operation_id = session.execute(
                text(
                    """SELECT id FROM billing_payment_operations
                WHERE subscription_id=:id AND kind='cancel' AND status <> 'done' ORDER BY created_at DESC LIMIT 1"""
                ),
                {"id": subscription.id},
            ).scalar_one_or_none()
    pending = False
    if operation_id:
        pending = not deliver_operation(str(operation_id))
    return {
        "effective_at": end,
        "status": "pending_sync" if pending else "scheduled",
        "operation_id": str(operation_id) if operation_id else None,
    }


def deliver_operation(operation_id: str) -> bool:
    base = os.getenv("BILLING_ADMIN_URL", "").rstrip("/")
    secret = os.getenv("BILLING_BRIDGE_SECRET", "")
    if not base or not secret:
        return False
    if not base.startswith("https://") and not base.startswith("http://localhost:"):
        return False
    body = json.dumps({"operation_id": operation_id}, separators=(",", ":"))
    timestamp = str(int(clock.time()))
    signature = hmac.new(
        secret.encode(), f"{timestamp}.{body}".encode(), hashlib.sha256
    ).hexdigest()
    try:
        response = httpx.post(
            f"{base}/api/stripe/operations",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Billing-Timestamp": timestamp,
                "X-Billing-Signature": signature,
            },
            timeout=20,
            follow_redirects=False,
        )
        return response.is_success
    except httpx.HTTPError:
        return False
