"""Cálculo de ciclos y consumo visual, separado de la autorización funcional."""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from alchify.database.engine import get_db_session
from alchify.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionRestaurant,
    BillingUsageEvent,
    Restaurant,
)
from alchify.reservations.domain import ReservationDomainError


ZERO = Decimal("0")


def add_months(value: date, months: int) -> date:
    """Suma meses conservando el día de anclaje cuando el calendario lo permite."""

    month_index = value.year * 12 + value.month - 1 + months
    year, zero_based_month = divmod(month_index, 12)
    month = zero_based_month + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def current_cycle(starts_on: date, interval_months: int, today: date) -> tuple[date, date]:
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
    """Expone el contrato visual; no activa, desactiva ni limita servicios."""

    def _load(self, restaurant_id: str, now: datetime | None = None) -> dict:
        instant = now or datetime.now(timezone.utc)
        with get_db_session() as session:
            subscription_row = session.execute(
                select(BillingSubscription, BillingPlan, Restaurant.timezone)
                .join(BillingPlan, BillingPlan.id == BillingSubscription.plan_id)
                .join(
                    BillingSubscriptionRestaurant,
                    BillingSubscriptionRestaurant.subscription_id == BillingSubscription.id,
                )
                .join(Restaurant, Restaurant.id == BillingSubscriptionRestaurant.restaurant_id)
                .where(
                    BillingSubscriptionRestaurant.restaurant_id == restaurant_id,
                    BillingSubscriptionRestaurant.left_at.is_(None),
                    BillingSubscription.active.is_(True),
                    BillingPlan.active.is_(True),
                )
                .execution_options(skip_tenant_scope=True)
            ).one_or_none()
            if subscription_row is None:
                raise ReservationDomainError(
                    "plan_no_configurado",
                    "Este restaurante todavía no tiene un plan visual configurado.",
                )

            subscription, plan, timezone_name = subscription_row
            local_timezone = ZoneInfo(timezone_name)
            local_today = instant.astimezone(local_timezone).date()
            cycle_start, cycle_end = current_cycle(
                subscription.starts_on,
                subscription.billing_interval_months,
                local_today,
            )
            cycle_start_utc = datetime.combine(cycle_start, time.min, local_timezone).astimezone(timezone.utc)
            cycle_end_utc = datetime.combine(cycle_end, time.min, local_timezone).astimezone(timezone.utc)

            components = session.execute(
                select(BillingPlanComponent)
                .where(
                    BillingPlanComponent.plan_id == plan.id,
                    BillingPlanComponent.enabled.is_(True),
                )
                .order_by(BillingPlanComponent.sort_order, BillingPlanComponent.id)
                .execution_options(skip_tenant_scope=True)
            ).scalars().all()

            member_rows = session.execute(
                select(Restaurant.id, Restaurant.name)
                .join(
                    BillingSubscriptionRestaurant,
                    BillingSubscriptionRestaurant.restaurant_id == Restaurant.id,
                )
                .where(
                    BillingSubscriptionRestaurant.subscription_id == subscription.id,
                    BillingSubscriptionRestaurant.left_at.is_(None),
                )
                .order_by(Restaurant.name, Restaurant.id)
                .execution_options(skip_tenant_scope=True)
            ).all()

            usage_rows = session.execute(
                select(
                    BillingUsageEvent.restaurant_id,
                    BillingUsageEvent.meter_code,
                    func.coalesce(func.sum(BillingUsageEvent.quantity), 0),
                )
                .where(
                    BillingUsageEvent.subscription_id == subscription.id,
                    BillingUsageEvent.occurred_at >= cycle_start_utc,
                    BillingUsageEvent.occurred_at < cycle_end_utc,
                )
                .group_by(BillingUsageEvent.restaurant_id, BillingUsageEvent.meter_code)
                .execution_options(skip_tenant_scope=True)
            ).all()

        usage_by_restaurant: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
        total_usage: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for member_id, meter_code, quantity in usage_rows:
            measured = _decimal(quantity)
            usage_by_restaurant[str(member_id)][str(meter_code)] += measured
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
            variable_total += overage_amount
            percentage = ZERO if included == 0 else min(Decimal("100"), used / included * 100)
            meters.append({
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
            })

        member_names = {str(member_id): name for member_id, name in member_rows}
        member_usage = [
            {
                "restaurant_id": str(member_id),
                "name": name,
                "usage": {
                    meter["code"]: _number(usage_by_restaurant[str(member_id)][meter["code"]])
                    for meter in meters
                },
            }
            for member_id, name in member_rows
        ]

        return {
            "subscription": subscription,
            "plan": plan,
            "components": components,
            "members": [
                {"restaurant_id": str(member_id), "name": member_names[str(member_id)]}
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

    def plan(self, restaurant_id: str) -> dict:
        data = self._load(restaurant_id)
        subscription = data["subscription"]
        plan = data["plan"]
        return {
            "informational_only": True,
            "subscription": {
                "id": int(subscription.id),
                "display_name": subscription.display_name or plan.name,
                "starts_on": subscription.starts_on,
                "billing_interval_months": int(subscription.billing_interval_months),
                "cycle_start": data["cycle_start"],
                "cycle_end": data["cycle_end"],
                "next_charge_on": data["cycle_end"],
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

    def consumption(self, restaurant_id: str) -> dict:
        data = self._load(restaurant_id)
        subscription = data["subscription"]
        plan = data["plan"]
        current_total = data["fixed_cycle"] + data["variable_total"]
        return {
            "informational_only": True,
            "display_name": subscription.display_name or plan.name,
            "currency": plan.currency,
            "cycle_start": data["cycle_start"],
            "cycle_end": data["cycle_end"],
            "next_charge_on": data["cycle_end"],
            "billing_interval_months": int(subscription.billing_interval_months),
            "shared_pool": len(data["members"]) > 1,
            "fixed_amount": float(data["fixed_cycle"].quantize(Decimal("0.01"))),
            "variable_amount": float(data["variable_total"].quantize(Decimal("0.01"))),
            "current_total": float(current_total.quantize(Decimal("0.01"))),
            "meters": data["meters"],
            "members": data["member_usage"],
        }
