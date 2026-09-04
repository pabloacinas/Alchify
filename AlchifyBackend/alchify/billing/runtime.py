"""Permisos operativos y medición idempotente del consumo real."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionRestaurant,
    BillingUsageEvent,
)


logger = logging.getLogger(__name__)
CAPABILITIES = frozenset(("voice", "sms", "whatsapp", "whatsapp-ai"))


@dataclass(frozen=True)
class Entitlement:
    allowed: bool
    meter_code: str | None = None
    reason: str | None = None
    observed: bool = False


class BillingEntitlementService:
    """Consulta el acuerdo activo sin cachear: los cambios del panel son inmediatos."""

    def check(self, capability: str, restaurant_id: str | None = None) -> Entitlement:
        if capability not in CAPABILITIES:
            raise ValueError(f"Capacidad desconocida: {capability}")
        restaurant_id = restaurant_id or Config.RESTAURANT_ID
        try:
            with get_db_session() as session:
                row = session.execute(
                    select(BillingSubscription, BillingPlan, BillingPlanComponent)
                    .join(BillingSubscriptionRestaurant, BillingSubscriptionRestaurant.subscription_id == BillingSubscription.id)
                    .join(BillingPlan, BillingPlan.id == BillingSubscription.plan_id)
                    .outerjoin(
                        BillingPlanComponent,
                        (BillingPlanComponent.plan_id == BillingPlan.id)
                        & (BillingPlanComponent.code == capability)
                        & BillingPlanComponent.enabled.is_(True),
                    )
                    .where(
                        BillingSubscriptionRestaurant.restaurant_id == restaurant_id,
                        BillingSubscriptionRestaurant.left_at.is_(None),
                        BillingSubscription.active.is_(True),
                        BillingPlan.active.is_(True),
                    )
                    .execution_options(skip_tenant_scope=True)
                ).one_or_none()
        except (SQLAlchemyError, RuntimeError) as error:
            logger.exception("billing_entitlement_fail_open restaurant_id=%s capability=%s error=%s", restaurant_id, capability, type(error).__name__)
            return Entitlement(True, reason="billing_unavailable")

        if row is None:
            decision = Entitlement(False, reason="plan_no_configurado")
        elif row[2] is None:
            decision = Entitlement(False, reason="servicio_no_incluido")
        elif not str(row[2].meter_code or "").strip():
            decision = Entitlement(False, reason="contador_no_configurado")
        else:
            decision = Entitlement(True, meter_code=str(row[2].meter_code))

        if Config.BILLING_ENFORCEMENT_MODE == "observe" and not decision.allowed:
            logger.warning("billing_entitlement_observed restaurant_id=%s capability=%s reason=%s", restaurant_id, capability, decision.reason)
            return Entitlement(True, meter_code=decision.meter_code, reason=decision.reason, observed=True)
        if not decision.allowed:
            logger.info("billing_entitlement_denied restaurant_id=%s capability=%s reason=%s", restaurant_id, capability, decision.reason)
        return decision


class BillingUsageService:
    """Inserta un único evento por hecho de proveedor, respetando el pool histórico."""

    def record_capability(
        self,
        capability: str,
        *,
        reference: str,
        source: str,
        quantity: Decimal | int | float = 1,
        occurred_at: datetime | None = None,
        details: dict | None = None,
        restaurant_id: str | None = None,
        session: Session | None = None,
    ) -> bool:
        restaurant_id = restaurant_id or Config.RESTAURANT_ID
        occurred_at = occurred_at or datetime.now(timezone.utc)
        entitlement = BillingEntitlementService().check(capability, restaurant_id)
        if not entitlement.meter_code:
            return False
        try:
            if session is not None:
                return self._record(session, restaurant_id, entitlement.meter_code, reference, source, quantity, occurred_at, details)
            with get_db_session() as db:
                return self._record(db, restaurant_id, entitlement.meter_code, reference, source, quantity, occurred_at, details)
        except (SQLAlchemyError, RuntimeError) as error:
            logger.exception("billing_usage_record_failed restaurant_id=%s source=%s error=%s", restaurant_id, source, type(error).__name__)
            return False

    @staticmethod
    def _record(session: Session, restaurant_id: str, meter_code: str, reference: str, source: str, quantity, occurred_at: datetime, details: dict | None) -> bool:
        membership = session.execute(
            select(BillingSubscriptionRestaurant.subscription_id)
            .join(BillingSubscription, BillingSubscription.id == BillingSubscriptionRestaurant.subscription_id)
            .where(
                BillingSubscriptionRestaurant.restaurant_id == restaurant_id,
                BillingSubscriptionRestaurant.joined_at <= occurred_at,
                (BillingSubscriptionRestaurant.left_at.is_(None) | (BillingSubscriptionRestaurant.left_at > occurred_at)),
            )
            .execution_options(skip_tenant_scope=True)
        ).scalar_one_or_none()
        if membership is None:
            logger.warning("billing_usage_unassigned restaurant_id=%s source=%s", restaurant_id, source)
            return False
        existing = session.execute(
            select(BillingUsageEvent).where(BillingUsageEvent.subscription_id == membership, BillingUsageEvent.reference == reference)
        ).scalar_one_or_none()
        safe_details = dict(details or {})
        if existing is not None:
            existing.details = {**dict(existing.details or {}), **safe_details}
            return False
        amount = Decimal(str(quantity)).quantize(Decimal("0.01"))
        if amount <= 0:
            return False
        session.add(BillingUsageEvent(
            subscription_id=membership,
            restaurant_id=restaurant_id,
            meter_code=meter_code,
            quantity=amount,
            occurred_at=occurred_at,
            source=source,
            reference=reference,
            details=safe_details,
        ))
        logger.info("billing_usage_recorded restaurant_id=%s meter=%s source=%s", restaurant_id, meter_code, source)
        return True


def twilio_status_callback_url() -> str | None:
    host = str(Config.TELEFONIA_PUBLIC_HOST or "").strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    return f"https://{host}/twilio/message-status" if host else None
