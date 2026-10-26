"""Cálculo de ciclos y consumo visual del acuerdo operativo."""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, time, timezone, timedelta
from types import SimpleNamespace
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionClinic,
    BillingUsageEvent,
    BillingCycle,
    Clinic,
)
from alchify_clinics.appointments.domain import AppointmentDomainError


ZERO = Decimal("0")


def add_months(value: date, months: int) -> date:
    """Suma meses conservando el día de anclaje cuando el calendario lo permite."""

    month_index = value.year * 12 + value.month - 1 + months
    year, zero_based_month = divmod(month_index, 12)
    month = zero_based_month + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def current_cycle(
    starts_on: date, interval_months: int, today: date
) -> tuple[date, date]:
    if today < starts_on:
        return starts_on, add_months(starts_on, interval_months)
    elapsed_months = (today.year - starts_on.year) * 12 + today.month - starts_on.month
    elapsed_intervals = max(0, elapsed_months // interval_months)
    cycle_start = add_months(starts_on, elapsed_intervals * interval_months)
    if cycle_start > today:
        elapsed_intervals = max(0, elapsed_intervals - 1)
        cycle_start = add_months(starts_on, elapsed_intervals * interval_months)
    return cycle_start, add_months(starts_on, (elapsed_intervals + 1) * interval_months)


def _decimal(value: object) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value or 0))


def _number(value: Decimal) -> int | float:
    normalized = value.quantize(Decimal("0.01"))
    if normalized == normalized.to_integral_value():
        return int(normalized)
    return float(normalized)


class BillingOverviewService:
    """Expone el acuerdo comercial sin bloquear servicios técnicos."""

    def _load(self, clinic_id: str, now: datetime | None = None) -> dict:
        instant = now or datetime.now(timezone.utc)
        with get_db_session() as session:
            subscription_row = session.execute(
                select(
                    BillingSubscription,
                    BillingPlan,
                    Clinic.timezone,
                    BillingSubscriptionClinic,
                )
                .join(BillingPlan, BillingPlan.id == BillingSubscription.plan_id)
                .join(
                    BillingSubscriptionClinic,
                    BillingSubscriptionClinic.subscription_id == BillingSubscription.id,
                )
                .join(Clinic, Clinic.id == BillingSubscriptionClinic.clinic_id)
                .where(
                    BillingSubscriptionClinic.clinic_id == clinic_id,
                    (
                        BillingSubscriptionClinic.left_at.is_(None)
                        | BillingSubscriptionClinic.cancellation_requested_at.is_not(
                            None
                        )
                    ),
                )
                .order_by(
                    BillingSubscriptionClinic.left_at.is_(None).desc(),
                    BillingSubscriptionClinic.id.desc(),
                )
                .limit(1)
                .execution_options(skip_tenant_scope=True)
            ).one_or_none()
            if subscription_row is None:
                raise AppointmentDomainError(
                    "plan_no_configurado",
                    "Este clinica todavía no tiene un plan visual configurado.",
                )

            subscription, plan, timezone_name, membership = subscription_row
            cutoffs = [
                value
                for value in (
                    membership.cancellation_effective_at,
                    subscription.cancellation_effective_at,
                )
                if value
            ]
            cutoff = min(cutoffs) if cutoffs else None
            status = (
                "cancelled"
                if cutoff and instant >= cutoff
                else (
                    "inactive"
                    if not subscription.active
                    else "cancellation_scheduled"
                    if cutoff
                    else "active"
                )
            )
            local_timezone = ZoneInfo(timezone_name)
            cycle_instant = (
                min(instant, cutoff - timedelta(microseconds=1)) if cutoff else instant
            )
            local_today = cycle_instant.astimezone(local_timezone).date()
            cycle_start, cycle_end = current_cycle(
                subscription.starts_on,
                subscription.billing_interval_months,
                local_today,
            )
            cycle_start_utc = datetime.combine(
                cycle_start, time.min, local_timezone
            ).astimezone(timezone.utc)
            cycle_end_utc = datetime.combine(
                cycle_end, time.min, local_timezone
            ).astimezone(timezone.utc)
            if (
                subscription.payment_provider == "stripe"
                and subscription.period_start
                and subscription.period_end
            ):
                cycle_start_utc, cycle_end_utc = (
                    subscription.period_start,
                    subscription.period_end,
                )
                if cutoff and cycle_start_utc >= cutoff:
                    closed = session.execute(
                        select(BillingCycle)
                        .where(
                            BillingCycle.subscription_id == subscription.id,
                            BillingCycle.period_end == cutoff,
                        )
                        .execution_options(skip_tenant_scope=True)
                    ).scalar_one_or_none()
                    cycle_start_utc = (
                        closed.period_start
                        if closed
                        else datetime.combine(
                            add_months(
                                cutoff.date(), -subscription.billing_interval_months
                            ),
                            cutoff.timetz(),
                        )
                    )
                    cycle_end_utc = cutoff
                cycle_start, cycle_end = (
                    cycle_start_utc.astimezone(local_timezone).date(),
                    cycle_end_utc.astimezone(local_timezone).date(),
                )
            if cutoff:
                cycle_end_utc = min(cycle_end_utc, cutoff)

            components = (
                session.execute(
                    select(BillingPlanComponent)
                    .where(
                        BillingPlanComponent.plan_id == plan.id,
                        BillingPlanComponent.enabled.is_(True),
                    )
                    .order_by(BillingPlanComponent.sort_order, BillingPlanComponent.id)
                    .execution_options(skip_tenant_scope=True)
                )
                .scalars()
                .all()
            )
            if subscription.agreement_snapshot:
                agreement = subscription.agreement_snapshot
                plan = SimpleNamespace(
                    id=plan.id,
                    name=agreement["name"],
                    description=agreement.get("description"),
                    currency=agreement["currency"],
                )
                components = [
                    SimpleNamespace(
                        **{
                            **item,
                            "fixed_fee": _decimal(item["fixed_fee"]),
                            "included_units": _decimal(item["included_units"]),
                            "overage_unit_price": _decimal(item["overage_unit_price"]),
                        }
                    )
                    for item in agreement["components"]
                    if item["enabled"]
                ]

            member_rows = session.execute(
                select(Clinic.id, Clinic.name)
                .join(
                    BillingSubscriptionClinic,
                    BillingSubscriptionClinic.clinic_id == Clinic.id,
                )
                .where(
                    BillingSubscriptionClinic.subscription_id == subscription.id,
                    BillingSubscriptionClinic.joined_at < cycle_end_utc,
                    (
                        BillingSubscriptionClinic.left_at.is_(None)
                        | (BillingSubscriptionClinic.left_at > cycle_start_utc)
                    ),
                )
                .order_by(Clinic.name, Clinic.id)
                .execution_options(skip_tenant_scope=True)
            ).all()

            usage_rows = session.execute(
                select(
                    BillingUsageEvent.clinic_id,
                    BillingUsageEvent.meter_code,
                    func.coalesce(func.sum(BillingUsageEvent.quantity), 0),
                )
                .where(
                    BillingUsageEvent.subscription_id == subscription.id,
                    BillingUsageEvent.occurred_at >= cycle_start_utc,
                    BillingUsageEvent.occurred_at < cycle_end_utc,
                    BillingUsageEvent.source != "demo"
                    if subscription.payment_provider == "stripe"
                    else True,
                )
                .group_by(BillingUsageEvent.clinic_id, BillingUsageEvent.meter_code)
                .execution_options(skip_tenant_scope=True)
            ).all()

        usage_by_clinic: dict[str, dict[str, Decimal]] = defaultdict(
            lambda: defaultdict(lambda: ZERO)
        )
        total_usage: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for member_id, meter_code, quantity in usage_rows:
            measured = _decimal(quantity)
            usage_by_clinic[str(member_id)][str(meter_code)] += measured
            total_usage[str(meter_code)] += measured

        interval = int(subscription.billing_interval_months)
        fixed_monthly = sum((_decimal(item.fixed_fee) for item in components), ZERO)
        fixed_cycle = fixed_monthly * interval
        meter_config: dict[str, dict] = {}
        for component in components:
            if not component.meter_code:
                continue
            meter = meter_config.setdefault(
                component.meter_code,
                {
                    "code": component.meter_code,
                    "name": component.name,
                    "unit_label": component.unit_label or "unidades",
                    "included": ZERO,
                    "overage_unit_price": ZERO,
                    "sort_order": component.sort_order,
                },
            )
            meter["included"] += _decimal(component.included_units) * interval
            meter["overage_unit_price"] = max(
                meter["overage_unit_price"],
                _decimal(component.overage_unit_price),
            )

        meters = []
        variable_total = ZERO
        for meter in sorted(meter_config.values(), key=lambda item: item["sort_order"]):
            used = total_usage[meter["code"]]
            included = meter["included"]
            overage = max(ZERO, used - included)
            remaining = max(ZERO, included - used)
            overage_amount = overage * meter["overage_unit_price"]
            if subscription.payment_provider == "stripe":
                overage_amount = overage_amount.quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            variable_total += overage_amount
            percentage = (
                ZERO if included == 0 else min(Decimal("100"), used / included * 100)
            )
            meters.append(
                {
                    "code": meter["code"],
                    "name": meter["name"],
                    "unit_label": meter["unit_label"],
                    "used": _number(used),
                    "included": _number(included),
                    "remaining": _number(remaining),
                    "overage": _number(overage),
                    "overage_unit_price": float(meter["overage_unit_price"]),
                    "overage_amount": float(overage_amount.quantize(Decimal("0.01"))),
                    "percentage": float(percentage.quantize(Decimal("0.1"))),
                }
            )

        member_names = {str(member_id): name for member_id, name in member_rows}
        member_usage = [
            {
                "clinic_id": str(member_id),
                "name": name,
                "usage": {
                    meter["code"]: _number(
                        usage_by_clinic[str(member_id)][meter["code"]]
                    )
                    for meter in meters
                },
            }
            for member_id, name in member_rows
        ]

        return {
            "subscription": subscription,
            "status": status,
            "cancellation_effective_at": cutoff,
            "period_start": cycle_start_utc,
            "period_end": cycle_end_utc,
            "plan": plan,
            "components": components,
            "members": [
                {"clinic_id": str(member_id), "name": member_names[str(member_id)]}
                for member_id, _name in member_rows
            ],
            "member_usage": member_usage,
            "cycle_start": cycle_start,
            "cycle_end": cycle_end,
            "fixed_monthly": fixed_monthly,
            "fixed_cycle": fixed_cycle,
            "variable_total": variable_total,
            "meters": meters,
        }

    def plan(self, clinic_id: str) -> dict:
        data = self._load(clinic_id)
        subscription = data["subscription"]
        plan = data["plan"]
        return {
            "informational_only": subscription.payment_provider != "stripe",
            "subscription": {
                "id": int(subscription.id),
                "display_name": subscription.display_name or plan.name,
                "starts_on": subscription.starts_on,
                "billing_interval_months": int(subscription.billing_interval_months),
                "cycle_start": data["cycle_start"],
                "cycle_end": data["cycle_end"],
                "next_charge_on": None
                if data["cancellation_effective_at"] or not subscription.active
                else data["cycle_end"],
                "status": data["status"],
                "payment_provider": subscription.payment_provider,
                "payment_status": subscription.payment_status,
                "cancellation_effective_at": data["cancellation_effective_at"],
                "period_start": data["period_start"],
                "period_end": data["period_end"],
                "shared_pool": len(data["members"]) > 1,
                "members": data["members"],
            },
            "plan": {
                "id": plan.id,
                "name": plan.name,
                "description": plan.description,
                "currency": plan.currency,
                "monthly_fixed_amount": float(data["fixed_monthly"]),
                "cycle_fixed_amount": float(data["fixed_cycle"]),
                "components": [
                    {
                        "code": item.code,
                        "name": item.name,
                        "description": item.description,
                        "fixed_fee": float(item.fixed_fee),
                        "meter_code": item.meter_code,
                        "included_units": _number(_decimal(item.included_units)),
                        "unit_label": item.unit_label,
                        "overage_unit_price": float(item.overage_unit_price),
                        "is_addon": bool(item.is_addon),
                    }
                    for item in data["components"]
                ],
            },
        }

    def consumption(self, clinic_id: str) -> dict:
        data = self._load(clinic_id)
        subscription = data["subscription"]
        plan = data["plan"]
        current_total = data["fixed_cycle"] + data["variable_total"]
        return {
            "informational_only": subscription.payment_provider != "stripe",
            "display_name": subscription.display_name or plan.name,
            "currency": plan.currency,
            "cycle_start": data["cycle_start"],
            "cycle_end": data["cycle_end"],
            "next_charge_on": None
            if data["cancellation_effective_at"] or not subscription.active
            else data["cycle_end"],
            "status": data["status"],
            "cancellation_effective_at": data["cancellation_effective_at"],
            "billing_interval_months": int(subscription.billing_interval_months),
            "shared_pool": len(data["members"]) > 1,
            "fixed_amount": float(data["fixed_cycle"].quantize(Decimal("0.01"))),
            "variable_amount": float(data["variable_total"].quantize(Decimal("0.01"))),
            "current_total": float(current_total.quantize(Decimal("0.01"))),
            "meters": data["meters"],
            "members": data["member_usage"],
        }
