"""Pruebas de permisos operativos y registro automático de consumo."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from alchify.billing.runtime import BillingMeterService, BillingUsageService
from alchify.database.models import (
    BillingPlanComponent,
    BillingSubscriptionRestaurant,
    BillingUsageEvent,
    Llamada,
)
from alchify.telephony.history import CallHistoryMetrics, ConversationAuditService


def test_capacidad_activa_registra_una_sola_vez(db_session):
    meter = BillingMeterService().resolve("sms")
    assert meter.meter_code == "sms_messages"

    usage = BillingUsageService()
    assert usage.record_capability("sms", reference="twilio:message:SM-runtime", source="twilio-sms") is True
    assert usage.record_capability("sms", reference="twilio:message:SM-runtime", source="twilio-sms") is False

    db_session.expire_all()
    rows = db_session.execute(select(BillingUsageEvent).where(BillingUsageEvent.reference == "twilio:message:SM-runtime")).scalars().all()
    assert len(rows) == 1
    assert rows[0].meter_code == "sms_messages"
    assert float(rows[0].quantity) == 1.0


def test_componente_desactivado_no_bloquea_y_no_asigna_contador(db_session):
    # El código del componente sólo es único dentro de cada plan. El runtime
    # de alchi-burger usa el plan base sembrado por la fixture.
    component = db_session.execute(
        select(BillingPlanComponent).where(
            BillingPlanComponent.plan_id == "base-medio-completo",
            BillingPlanComponent.code == "sms",
        )
    ).scalar_one()
    component.enabled = False
    db_session.commit()

    meter = BillingMeterService().resolve("sms")
    assert meter.meter_code is None
    assert meter.reason == "servicio_no_incluido"
    assert BillingUsageService().record_capability(
        "sms", reference="twilio:message:SM-sin-contador", source="twilio-sms"
    ) is False


def test_finalizar_llamada_mide_minutos_ia_e_idempotente(db_session):
    history = ConversationAuditService()
    now = datetime.now(timezone.utc)
    # La llamada de prueba comenzó antes de ``now``; la membresía sembrada por
    # la fixture se crea en ``now``. Hacemos explícita la precondición real:
    # el restaurante ya pertenecía al pool cuando empezó la llamada.
    membership = db_session.execute(
        select(BillingSubscriptionRestaurant).where(
            BillingSubscriptionRestaurant.restaurant_id == "alchi-burger",
            BillingSubscriptionRestaurant.left_at.is_(None),
        )
    ).scalar_one()
    membership.joined_at = now - timedelta(days=1)
    db_session.commit()
    call = Llamada(restaurant_id="alchi-burger", telefono="600000000", call_sid="CA-runtime", iniciada_en=now - timedelta(seconds=90))
    db_session.add(call)
    db_session.commit()
    history.finalizar_llamada(
        llamada_id=call.id,
        estado="completada",
        metrics=CallHistoryMetrics(None, ()),
        log_crudo=None,
        log_real=None,
        finalizada_en=now + timedelta(seconds=90),
        call_sid="CA-runtime",
    )
    history.finalizar_llamada(
        llamada_id=call.id,
        estado="completada",
        metrics=CallHistoryMetrics(None, ()),
        log_crudo=None,
        log_real=None,
        finalizada_en=now + timedelta(seconds=90),
        call_sid="CA-runtime",
    )

    db_session.expire_all()
    rows = db_session.execute(select(BillingUsageEvent).where(BillingUsageEvent.reference == "twilio:call:CA-runtime")).scalars().all()
    assert len(rows) == 1
    assert rows[0].meter_code == "voice_minutes"
    assert float(rows[0].quantity) >= 1.49
