"""Configuración orientativa de los restaurantes de demostración."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from alchify.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionRestaurant,
    BillingUsageEvent,
    Restaurant,
)


PLAN_DEFINITIONS = {
    "complete-ronda14": {
        "name": "Complete",
        "description": "Plan Complete con chatbot de WhatsApp y complemento SMS.",
        "components": (
            ("voice", "Plan Complete", "200 minutos al mes", "119.99", "voice_minutes", "200", "minutos", "0.4000", False),
            ("whatsapp", "Confirmaciones y avisos por WhatsApp", "100 mensajes al mes", "0.00", "whatsapp_messages", "100", "mensajes", "0.1500", False),
            ("whatsapp-ai", "Chatbot de WhatsApp", "200 mensajes al mes", "29.99", "whatsapp_chatbot_messages", "200", "mensajes", "0.1500", True),
            ("sms", "Complemento SMS", "100 SMS al mes", "19.99", "sms_messages", "100", "SMS", "0.1500", True),
        ),
    },
    "base-medio-completo": {
        "name": "Plan Base medio",
        "description": "Plan orientativo con voz y todos los add-ons del ejemplo comercial.",
        "components": (
            ("voice", "Atención telefónica IA", "2.500 minutos al mes", "199.00", "voice_minutes", "2500", "minutos", "0.1000", False),
            ("sms", "Add-on SMS", "500 SMS al mes", "59.00", "sms_messages", "500", "SMS", "0.1400", True),
            ("whatsapp", "Add-on WhatsApp", "1.000 mensajes al mes", "19.00", "whatsapp_messages", "1000", "mensajes", "0.0300", True),
            ("whatsapp-ai", "Asistente WhatsApp IA", "Chatbot y 2.000 mensajes adicionales al mes", "49.00", "whatsapp_messages", "2000", "mensajes", "0.0300", True),
        ),
    },
    "caprichos-salinas-coste": {
        "name": "Caprichos Salinas · coste",
        "description": "Plan mensual individual configurado al coste del servicio.",
        "components": (
            ("voice", "Atención telefónica IA", "900 minutos al mes", "40.00", "voice_minutes", "900", "minutos", "0.0400", False),
            ("sms", "Add-on SMS", "315 SMS al mes", "24.00", "sms_messages", "315", "SMS", "0.0750", True),
            ("whatsapp", "Add-on WhatsApp", "315 mensajes al mes", "3.00", "whatsapp_messages", "315", "mensajes", "0.0080", True),
            ("whatsapp-ai", "Asistente WhatsApp IA", "Chatbot con el mismo límite de WhatsApp", "0.00", "whatsapp_chatbot_messages", "315", "mensajes", "0.0080", True),
        ),
    },
    "caprichos-oviedo-coste": {
        "name": "Caprichos Oviedo · coste",
        "description": "Plan mensual individual configurado al coste del servicio.",
        "components": (
            ("voice", "Atención telefónica IA", "1.300 minutos al mes", "50.00", "voice_minutes", "1300", "minutos", "0.0400", False),
            ("sms", "Add-on SMS", "455 SMS al mes", "34.00", "sms_messages", "455", "SMS", "0.0750", True),
            ("whatsapp", "Add-on WhatsApp", "455 mensajes al mes", "4.00", "whatsapp_messages", "455", "mensajes", "0.0080", True),
            ("whatsapp-ai", "Asistente WhatsApp IA", "Chatbot con el mismo límite de WhatsApp", "0.00", "whatsapp_chatbot_messages", "455", "mensajes", "0.0080", True),
        ),
    },
}


def _ensure_plan(session: Session, plan_id: str) -> BillingPlan:
    definition = PLAN_DEFINITIONS[plan_id]
    plan = session.get(BillingPlan, plan_id)
    if plan is None:
        plan = BillingPlan(
            id=plan_id,
            name=definition["name"],
            description=definition["description"],
            currency="EUR",
            active=True,
        )
        session.add(plan)
        session.flush()
    existing_codes = set(session.execute(
        select(BillingPlanComponent.code).where(BillingPlanComponent.plan_id == plan_id)
    ).scalars())
    for order, component in enumerate(definition["components"]):
        code, name, description, fee, meter, included, unit, overage, addon = component
        if code in existing_codes:
            continue
        session.add(BillingPlanComponent(
            plan_id=plan_id,
            code=code,
            name=name,
            description=description,
            fixed_fee=Decimal(fee),
            meter_code=meter,
            included_units=Decimal(included),
            unit_label=unit,
            overage_unit_price=Decimal(overage),
            is_addon=addon,
            enabled=True,
            sort_order=order,
        ))
    return plan


def _membership(session: Session, restaurant_id: str) -> BillingSubscriptionRestaurant | None:
    return session.execute(
        select(BillingSubscriptionRestaurant)
        .where(
            BillingSubscriptionRestaurant.restaurant_id == restaurant_id,
            BillingSubscriptionRestaurant.left_at.is_(None),
        )
        .execution_options(skip_tenant_scope=True)
    ).scalar_one_or_none()


def _ensure_subscription(
    session: Session,
    *,
    plan_id: str,
    display_name: str,
    starts_on: date,
    interval_months: int,
    restaurant_ids: list[str],
) -> BillingSubscription | None:
    available_ids = [restaurant_id for restaurant_id in restaurant_ids if _membership(session, restaurant_id) is None]
    existing = session.execute(
        select(BillingSubscription)
        .where(
            BillingSubscription.plan_id == plan_id,
            BillingSubscription.display_name == display_name,
            BillingSubscription.active.is_(True),
        )
        .execution_options(skip_tenant_scope=True)
    ).scalar_one_or_none()
    if existing is None and not available_ids:
        return None
    subscription = existing
    if subscription is None:
        subscription = BillingSubscription(
            plan_id=plan_id,
            display_name=display_name,
            starts_on=starts_on,
            billing_interval_months=interval_months,
            active=True,
        )
        session.add(subscription)
        session.flush()
    for restaurant_id in available_ids:
        session.add(BillingSubscriptionRestaurant(
            subscription_id=subscription.id,
            restaurant_id=restaurant_id,
        ))
    session.flush()
    return subscription


def _ensure_usage(
    session: Session,
    subscription: BillingSubscription | None,
    restaurant_id: str,
    values: dict[str, Decimal],
) -> None:
    if subscription is None:
        return
    membership = _membership(session, restaurant_id)
    if membership is None or membership.subscription_id != subscription.id:
        return
    instant = datetime.now(timezone.utc) - timedelta(days=2)
    for meter_code, quantity in values.items():
        reference = f"demo:{restaurant_id}:{meter_code}"
        exists = session.execute(
            select(BillingUsageEvent.id).where(
                BillingUsageEvent.subscription_id == subscription.id,
                BillingUsageEvent.reference == reference,
            )
        ).scalar_one_or_none()
        if exists is None:
            session.add(BillingUsageEvent(
                subscription_id=subscription.id,
                restaurant_id=restaurant_id,
                meter_code=meter_code,
                quantity=quantity,
                occurred_at=instant,
                source="demo",
                reference=reference,
                details={"sample": True},
            ))


def ensure_example_billing(session: Session) -> None:
    """Inserta solo valores ausentes y conserva cualquier edición hecha en DB."""

    known_ids = set(session.execute(
        select(Restaurant.id)
        .where(Restaurant.id.in_(("alchi-burger", "caprichos-salinas", "caprichos-oviedo", "ronda14")))
        .execution_options(skip_tenant_scope=True)
    ).scalars())
    if not known_ids:
        return

    today = date.today()
    alchi_plan = _ensure_plan(session, "base-medio-completo")
    for plan_id in ("caprichos-salinas-coste", "caprichos-oviedo-coste", "complete-ronda14"):
        _ensure_plan(session, plan_id)
    del alchi_plan

    alchi_subscription = None
    if "alchi-burger" in known_ids:
        alchi_subscription = _ensure_subscription(
            session,
            plan_id="base-medio-completo",
            display_name="Plan Base medio",
            starts_on=today - timedelta(days=19),
            interval_months=1,
            restaurant_ids=["alchi-burger"],
        )
        if alchi_subscription is None:
            membership = _membership(session, "alchi-burger")
            if membership is not None:
                alchi_subscription = session.get(BillingSubscription, membership.subscription_id)
        if alchi_subscription and alchi_subscription.plan_id == "base-medio-completo":
            _ensure_usage(session, alchi_subscription, "alchi-burger", {
                "voice_minutes": Decimal("2740"),
                "sms_messages": Decimal("560"),
                "whatsapp_messages": Decimal("3210"),
            })

    for restaurant_id, plan_id, display_name in (
        ("caprichos-salinas", "caprichos-salinas-coste", "Caprichos Salinas · coste"),
        ("caprichos-oviedo", "caprichos-oviedo-coste", "Caprichos Oviedo · coste"),
    ):
        if restaurant_id in known_ids:
            _ensure_subscription(
                session,
                plan_id=plan_id,
                display_name=display_name,
                starts_on=today,
                interval_months=1,
                restaurant_ids=[restaurant_id],
            )

    if "ronda14" in known_ids:
        _ensure_subscription(
            session,
            plan_id="complete-ronda14",
            display_name="Complete + Chatbot WhatsApp + SMS",
            starts_on=today,
            interval_months=1,
            restaurant_ids=["ronda14"],
        )


def main() -> None:
    """Carga los ejemplos sin depender del alta o contraseña de usuarios."""

    from alchify.database.engine import get_db_session

    with get_db_session() as session:
        ensure_example_billing(session)


if __name__ == "__main__":
    main()
