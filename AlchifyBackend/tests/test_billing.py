"""Planes visuales, ciclos de cobro y pools compartidos."""

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from alchify.billing.sample_data import ensure_example_billing
from alchify.billing.service import BillingOverviewService, add_months, current_cycle
from alchify.database.models import BillingSubscriptionRestaurant, Restaurant
from alchify.telephony.server import app


@pytest.fixture
def client(db_session):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert response.status_code == 200, response.text
    client.headers.update({"Authorization": f"Bearer {response.json()['access_token']}"})
    return client


def test_plan_medio_y_consumo_estimado_del_ejemplo(client):
    plan_response = client.get("/api/v1/cuenta/plan")
    assert plan_response.status_code == 200, plan_response.text
    body = plan_response.json()

    assert body["informational_only"] is False
    assert body["subscription"]["display_name"] == "Plan Base medio"
    assert body["subscription"]["billing_interval_months"] == 1
    assert body["subscription"]["shared_pool"] is False
    assert body["plan"]["monthly_fixed_amount"] == 326.0
    assert len(body["plan"]["components"]) == 4
    assert {item["meter_code"] for item in body["plan"]["components"]} == {
        "voice_minutes", "sms_messages", "whatsapp_messages",
    }

    consumption_response = client.get("/api/v1/cuenta/consumo")
    assert consumption_response.status_code == 200, consumption_response.text
    consumption = consumption_response.json()
    assert consumption["fixed_amount"] == 326.0
    assert consumption["variable_amount"] == 38.7
    assert consumption["current_total"] == 364.7
    meters = {item["code"]: item for item in consumption["meters"]}
    assert meters["voice_minutes"]["included"] == 2500
    assert meters["voice_minutes"]["used"] == 2740
    assert meters["sms_messages"]["overage_amount"] == 8.4
    assert meters["whatsapp_messages"]["included"] == 3000


def test_caprichos_tiene_planes_individuales_mensuales_sin_consumo(db_session):
    template = db_session.get(Restaurant, "alchi-burger")
    for restaurant_id, location in (
        ("caprichos-salinas", "Salinas"),
        ("caprichos-oviedo", "Oviedo"),
    ):
        existing = db_session.execute(
            select(Restaurant)
            .where(Restaurant.id == restaurant_id)
            .execution_options(skip_tenant_scope=True)
        ).scalar_one_or_none()
        if existing is not None:
            continue
        db_session.add(Restaurant(
            id=restaurant_id,
            name=f"Caprichos {location}",
            assistant_name="Capi",
            timezone=template.timezone,
            language=template.language,
            reservation_duration_minutes=template.reservation_duration_minutes,
            max_party_size=template.max_party_size,
            contact_email=f"{restaurant_id}@example.test",
            initial_greeting="Hola",
            reservation_farewell="Adiós",
            phone_reservation_farewell="Adiós",
            sms_reservation_template="{codigo}",
            sms_cancellation_message="{nombre}",
            whatsapp_reservation_template="{codigo}",
            active=True,
        ))
    db_session.flush()
    ensure_example_billing(db_session)
    db_session.commit()

    salinas = BillingOverviewService().plan("caprichos-salinas")
    oviedo = BillingOverviewService().consumption("caprichos-oviedo")

    assert salinas["subscription"]["display_name"] == "Caprichos Salinas · coste"
    assert salinas["subscription"]["billing_interval_months"] == 1
    assert salinas["subscription"]["shared_pool"] is False
    assert salinas["subscription"]["members"] == [
        {"restaurant_id": "caprichos-salinas", "name": "Caprichos Salinas"},
    ]
    assert oviedo["fixed_amount"] == 88.0
    assert oviedo["variable_amount"] == 0.0
    assert len(oviedo["members"]) == 1
    assert oviedo["meters"][0]["used"] == 0


def test_ciclo_mensual_conserva_anclaje_y_ajusta_fin_de_mes():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert current_cycle(date(2026, 1, 31), 1, date(2026, 2, 28)) == (
        date(2026, 2, 28),
        date(2026, 3, 31),
    )


def test_membresia_conserva_periodos_historicos_al_reincorporar_sede(db_session):
    current = db_session.execute(
        select(BillingSubscriptionRestaurant)
        .where(
            BillingSubscriptionRestaurant.restaurant_id == "alchi-burger",
            BillingSubscriptionRestaurant.left_at.is_(None),
        )
        .execution_options(skip_tenant_scope=True)
    ).scalar_one()
    current.left_at = datetime.now(timezone.utc)
    db_session.flush()

    db_session.add(BillingSubscriptionRestaurant(
        subscription_id=current.subscription_id,
        restaurant_id=current.restaurant_id,
    ))
    db_session.commit()

    periods = db_session.execute(
        select(BillingSubscriptionRestaurant)
        .where(BillingSubscriptionRestaurant.restaurant_id == "alchi-burger")
        .order_by(BillingSubscriptionRestaurant.joined_at)
        .execution_options(skip_tenant_scope=True)
    ).scalars().all()
    assert len(periods) == 2
    assert sum(period.left_at is None for period in periods) == 1
