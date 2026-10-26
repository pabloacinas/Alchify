"""Create/update an explicit local agreement. No Stripe calls or restaurant contracts."""
import argparse, json, sys
from pathlib import Path
from datetime import date
from decimal import Decimal
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    BillingPlan,
    BillingPlanComponent,
    BillingSubscription,
    BillingSubscriptionClinic,
    PricingCatalog,
)


def apply_plan(data):
    with get_db_session() as db:
        plan = db.get(BillingPlan, data["id"])
        if not plan:
            plan = BillingPlan(
                id=data["id"], name=data["name"], currency="EUR", active=True
            )
            db.add(plan)
            db.flush()
        plan.name = data["name"]
        for v in data["components"]:
            if v["code"] not in ("voice", "sms", "whatsapp", "whatsapp-ai"):
                raise ValueError("Unsupported capability")
            component = db.scalar(
                select(BillingPlanComponent)
                .where(
                    BillingPlanComponent.plan_id == plan.id,
                    BillingPlanComponent.code == v["code"],
                )
                .execution_options(skip_tenant_scope=True)
            )
            if component is None:
                component = BillingPlanComponent(
                    plan_id=plan.id, code=v["code"], name=v["name"]
                )
                db.add(component)
            for key in (
                "meter_code",
                "fixed_fee",
                "included_units",
                "unit_label",
                "overage_unit_price",
                "enabled",
            ):
                setattr(component, key, v[key])
        member = db.scalar(
            select(BillingSubscriptionClinic)
            .where(
                BillingSubscriptionClinic.clinic_id == Config.CLINIC_ID,
                BillingSubscriptionClinic.left_at.is_(None),
            )
            .execution_options(skip_tenant_scope=True)
        )
        if not member:
            if data.get("subscription_id"):
                sub = db.get(BillingSubscription, int(data["subscription_id"]))
                if sub is None or sub.plan_id != plan.id or not sub.active:
                    raise ValueError(
                        "Pool subscription is not active or has another plan"
                    )
                db.add(
                    BillingSubscriptionClinic(
                        subscription_id=sub.id, clinic_id=Config.CLINIC_ID
                    )
                )
                return
            sub = BillingSubscription(
                plan_id=plan.id,
                starts_on=date.fromisoformat(data["starts_on"]),
                billing_interval_months=1,
                active=True,
                payment_provider="local",
            )
            db.add(sub)
            db.flush()
            db.add(
                BillingSubscriptionClinic(
                    subscription_id=sub.id, clinic_id=Config.CLINIC_ID
                )
            )
        elif db.get(BillingSubscription, member.subscription_id).plan_id != plan.id:
            raise ValueError(
                "Existing agreement differs; close it explicitly rather than overwriting history"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    args = parser.parse_args()
    apply_plan(json.loads(Path(args.manifest).read_text(encoding="utf-8")))
    print("Local clinic agreement configured")
