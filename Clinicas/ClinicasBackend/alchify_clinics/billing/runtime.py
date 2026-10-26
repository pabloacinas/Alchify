"""Resolución de contadores y medición idempotente del consumo real."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionClinic,
    BillingUsageEvent,
)


logger = logging.getLogger(__name__)
CAPABILITIES = frozenset(("voice", "sms", "whatsapp", "whatsapp-ai"))


@dataclass(frozen=True)
class MeterResolution:
    meter_code: str | None = None
    reason: str | None = None


class BillingMeterService:
    """Resuelve el contador comercial activo, sin autorizar servicios.

    La configuración técnica de cada clinica es la única que habilita voz,
    SMS, WhatsApp y chatbot. Si no hay plan, componente o contador, el hecho
    operativo continúa y simplemente no genera una medición comercial.
    """

    def resolve(
        self,
        capability: str,
        clinic_id: str | None = None,
        occurred_at: datetime | None = None,
    ) -> MeterResolution:
        if capability not in CAPABILITIES:
            raise ValueError(f"Capacidad desconocida: {capability}")
        clinic_id = clinic_id or Config.CLINIC_ID
        instant = occurred_at or datetime.now(timezone.utc)
        try:
            with get_db_session() as session:
                row = session.execute(
                    select(BillingSubscription, BillingPlan, BillingPlanComponent)
                    .join(
                        BillingSubscriptionClinic,
                        BillingSubscriptionClinic.subscription_id
                        == BillingSubscription.id,
                    )
                    .join(BillingPlan, BillingPlan.id == BillingSubscription.plan_id)
                    .outerjoin(
                        BillingPlanComponent,
                        (BillingPlanComponent.plan_id == BillingPlan.id)
                        & (BillingPlanComponent.code == capability)
                        & BillingPlanComponent.enabled.is_(True),
                    )
                    .where(
                        BillingSubscriptionClinic.clinic_id == clinic_id,
                        BillingSubscriptionClinic.joined_at <= instant,
                        (
                            BillingSubscriptionClinic.left_at.is_(None)
                            | (BillingSubscriptionClinic.left_at > instant)
                        ),
                        (
                            BillingSubscriptionClinic.cancellation_effective_at.is_(
                                None
                            )
                            | (
                                BillingSubscriptionClinic.cancellation_effective_at
                                > instant
                            )
                        ),
                        (
                            BillingSubscription.cancellation_effective_at.is_(None)
                            | (BillingSubscription.cancellation_effective_at > instant)
                        ),
                        (
                            BillingSubscription.active.is_(True)
                            | (BillingSubscription.cancellation_effective_at > instant)
                        ),
                        (
                            BillingPlan.active.is_(True)
                            | (BillingSubscription.payment_provider == "stripe")
                        ),
                    )
                    .execution_options(skip_tenant_scope=True)
                ).one_or_none()
        except (SQLAlchemyError, RuntimeError) as error:
            logger.exception(
                "billing_usage_meter_lookup_failed clinic_id=%s capability=%s error=%s",
                clinic_id,
                capability,
                type(error).__name__,
            )
            return MeterResolution(reason="billing_unavailable")

        if row is None:
            logger.info(
                "billing_usage_meter_unconfigured clinic_id=%s capability=%s reason=plan_no_configurado",
                clinic_id,
                capability,
            )
            return MeterResolution(reason="plan_no_configurado")
        if row[0].agreement_snapshot:
            component = next(
                (
                    item
                    for item in row[0].agreement_snapshot["components"]
                    if item["code"] == capability and item["enabled"]
                ),
                None,
            )
            if component is None:
                return MeterResolution(reason="servicio_no_incluido")
            return MeterResolution(
                meter_code=component.get("meter_code"),
                reason=None
                if component.get("meter_code")
                else "contador_no_configurado",
            )
        if row[2] is None:
            logger.info(
                "billing_usage_meter_unconfigured clinic_id=%s capability=%s reason=servicio_no_incluido",
                clinic_id,
                capability,
            )
            return MeterResolution(reason="servicio_no_incluido")
        meter_code = str(row[2].meter_code or "").strip()
        if not meter_code:
            logger.info(
                "billing_usage_meter_unconfigured clinic_id=%s capability=%s reason=contador_no_configurado",
                clinic_id,
                capability,
            )
            return MeterResolution(reason="contador_no_configurado")
        return MeterResolution(meter_code=meter_code)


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
        clinic_id: str | None = None,
        session: Session | None = None,
    ) -> bool:
        clinic_id = clinic_id or Config.CLINIC_ID
        occurred_at = occurred_at or datetime.now(timezone.utc)
        meter = BillingMeterService().resolve(capability, clinic_id, occurred_at)
        if not meter.meter_code:
            return False
        try:
            if session is not None:
                return self._record(
                    session,
                    clinic_id,
                    meter.meter_code,
                    reference,
                    source,
                    quantity,
                    occurred_at,
                    details,
                )
            with get_db_session() as db:
                return self._record(
                    db,
                    clinic_id,
                    meter.meter_code,
                    reference,
                    source,
                    quantity,
                    occurred_at,
                    details,
                )
        except (SQLAlchemyError, RuntimeError) as error:
            logger.exception(
                "billing_usage_record_failed clinic_id=%s source=%s error=%s",
                clinic_id,
                source,
                type(error).__name__,
            )
            return False

    @staticmethod
    def _record(
        session: Session,
        clinic_id: str,
        meter_code: str,
        reference: str,
        source: str,
        quantity,
        occurred_at: datetime,
        details: dict | None,
    ) -> bool:
        membership = session.execute(
            select(BillingSubscriptionClinic.subscription_id)
            .join(
                BillingSubscription,
                BillingSubscription.id == BillingSubscriptionClinic.subscription_id,
            )
            .where(
                BillingSubscriptionClinic.clinic_id == clinic_id,
                BillingSubscriptionClinic.joined_at <= occurred_at,
                (
                    BillingSubscriptionClinic.left_at.is_(None)
                    | (BillingSubscriptionClinic.left_at > occurred_at)
                ),
                (
                    BillingSubscriptionClinic.cancellation_effective_at.is_(None)
                    | (
                        BillingSubscriptionClinic.cancellation_effective_at
                        > occurred_at
                    )
                ),
                (
                    BillingSubscription.cancellation_effective_at.is_(None)
                    | (BillingSubscription.cancellation_effective_at > occurred_at)
                ),
            )
            .execution_options(skip_tenant_scope=True)
        ).scalar_one_or_none()
        if membership is None:
            logger.warning(
                "billing_usage_unassigned clinic_id=%s source=%s", clinic_id, source
            )
            return False
        existing = session.execute(
            select(BillingUsageEvent).where(
                BillingUsageEvent.subscription_id == membership,
                BillingUsageEvent.reference == reference,
            )
        ).scalar_one_or_none()
        safe_details = dict(details or {})
        if existing is not None:
            existing.details = {**dict(existing.details or {}), **safe_details}
            return False
        amount = Decimal(str(quantity)).quantize(Decimal("0.01"))
        if amount <= 0:
            return False
        session.add(
            BillingUsageEvent(
                subscription_id=membership,
                clinic_id=clinic_id,
                meter_code=meter_code,
                quantity=amount,
                occurred_at=occurred_at,
                source=source,
                reference=reference,
                details=safe_details,
            )
        )
        logger.info(
            "billing_usage_recorded clinic_id=%s meter=%s source=%s",
            clinic_id,
            meter_code,
            source,
        )
        return True


def twilio_status_callback_url() -> str | None:
    host = (
        str(Config.TELEFONIA_PUBLIC_HOST or "")
        .strip()
        .removeprefix("https://")
        .removeprefix("http://")
        .rstrip("/")
    )
    return f"https://{host}/twilio/message-status" if host else None
