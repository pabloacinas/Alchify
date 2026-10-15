"""Real PostgreSQL regressions: SessionLocal has autoflush=False."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, select

from alchify.config import Config
from alchify.database.models import (
    CallAIUsageEvent, CallCostComponent, CallEconomics, FxRate, Llamada, PricingCatalog,
)
from alchify.economics import reconcile, repair
from alchify.economics.service import EconomicsService, _pricing_row


AT = datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc)
MODEL = "economics-test-model"
REGION = "europe-southwest1"


@pytest.fixture
def call(db_session, monkeypatch):
    session = db_session
    session.execute(delete(PricingCatalog).where(PricingCatalog.model == MODEL))
    session.execute(delete(FxRate))
    session.add(FxRate(rate_date=AT.date(), base_currency="USD", quote_currency="EUR",
        rate=Decimal("0.8"), source="test"))
    row = Llamada(restaurant_id=Config.RESTAURANT_ID, telefono="test",
        call_sid="CA" + "a" * 32, estado="completada",
        iniciada_en=AT - timedelta(seconds=60), finalizada_en=AT)
    session.add(row)
    session.flush()
    summary = CallEconomics(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
        local_duration_seconds=60, runtime_snapshot={"usage_event_count": 2},
        audit_metadata={"usage_capture": {"service": "vertex-ai-live"},
            "usage_pricing_complete": False})
    session.add(summary)
    session.flush()
    # Deliberately absurd raw payload: the calculation must use saved deltas.
    for index in (0, 1):
        session.add(CallAIUsageEvent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
            session_index=index, connection_id=f"connection-{index}", event_index=index,
            model=MODEL, region=REGION, observed_at=AT,
            input_audio_tokens=100, total_tokens=100,
            raw_usage={"totalTokenCount": 1000000}))
    session.add(PricingCatalog(provider="google", service="vertex-ai-live",
        model=MODEL, region=None, metric="input_audio_tokens", unit="1M_token",
        unit_rate=Decimal("3"), currency="USD", effective_from=AT - timedelta(days=1),
        source_url="https://example.test/pricing"))
    session.commit()

    @contextmanager
    def transaction():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    monkeypatch.setattr(reconcile, "get_db_session", transaction)
    monkeypatch.setattr(repair, "get_db_session", transaction)
    monkeypatch.setattr(reconcile, "refresh_fx_rate", lambda *_args, **_kwargs: Decimal("0.8"))
    return row, summary, session


def client():
    resource = SimpleNamespace(price="-0.01", price_unit="USD", duration="60",
        end_time=AT, status="completed", date_updated=AT)

    class Calls:
        def __call__(self, _sid):
            return SimpleNamespace(fetch=lambda: resource)

        def list(self, **_kwargs):
            return []

    return SimpleNamespace(calls=Calls())


def test_new_components_visible_before_commit_and_saved_deltas_are_priced(call):
    row, summary, session = call
    assert session.autoflush is False
    assert reconcile.reconcile_call(row.id, client=client()) == "final"
    session.refresh(summary)
    assert summary.total_call_cost == Decimal("0.008480000000")
    assert summary.cost_per_minute == summary.total_call_cost
    assert summary.status == "final"
    assert summary.next_attempt_at is None
    gemini = session.scalar(select(CallCostComponent).where(CallCostComponent.provider == "google"))
    assert gemini.quantity == 200  # both sessions, never raw cumulative totals
    assert summary.audit_metadata["usage_pricing_complete"] is True


def test_missing_tariff_stays_queued_and_converges(call):
    row, summary, session = call
    session.execute(delete(PricingCatalog).where(PricingCatalog.model == MODEL))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "pending"
    assert summary.status == "partial"
    assert summary.next_attempt_at is not None
    assert "gemini_tariff_missing" in summary.audit_metadata["incomplete_reasons"]
    session.add(PricingCatalog(provider="google", service="vertex-ai-live", model=MODEL,
        region=None, metric="input_audio_tokens", unit="1M_token", unit_rate=3,
        currency="USD", effective_from=AT - timedelta(days=1), source_url="test"))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "final"
    assert session.scalar(select(func.count()).select_from(CallCostComponent)) == 2


def test_missing_fx_on_new_lines_stays_partial(call):
    row, summary, session = call
    session.execute(delete(FxRate))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "pending"
    assert "fx_missing" in summary.audit_metadata["incomplete_reasons"]
    assert summary.next_attempt_at is not None
    session.add(FxRate(rate_date=AT.date(), base_currency="USD", quote_currency="EUR",
        rate=Decimal("0.8"), source="test"))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "final"
    assert summary.total_call_cost == Decimal("0.008480000000")


def test_missing_modalities_is_terminal_even_with_twilio_price(call):
    row, summary, session = call
    for event in session.scalars(select(CallAIUsageEvent)):
        event.input_audio_tokens = 0
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "pending"
    assert "usage_modality_missing" in summary.audit_metadata["incomplete_reasons"]
    assert summary.next_attempt_at is None


def test_unpriced_transfer_child_keeps_queue_open(call):
    row, summary, _session = call
    fake = client()
    fake.calls.list = lambda **_kwargs: [SimpleNamespace(sid="CAchild")]
    original = fake.calls.__class__.__call__
    fake.calls.__class__.__call__ = lambda self, sid: (
        SimpleNamespace(fetch=lambda: SimpleNamespace(price=None, duration=None, to=None))
        if sid == "CAchild" else original(self, sid)
    )
    assert reconcile.reconcile_call(row.id, client=fake) == "pending"
    assert "twilio_children_incomplete" in summary.audit_metadata["incomplete_reasons"]
    assert summary.next_attempt_at is not None


def test_legacy_metric_line_is_updated_without_duplicate_when_tariff_changes(call):
    row, summary, session = call
    session.add(CallCostComponent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
        component_type="voice", provider="google", service="vertex-ai-live",
        accuracy="usage_calculated", cost_basis="gross", quantity=100,
        native_amount=Decimal("0.0001"), native_currency="USD",
        reporting_amount=Decimal("0.00008"), reporting_currency="EUR",
        pricing_version="pricing_catalog:old", idempotency_key="vertex-ai-live:legacy:old-rate",
        raw_metadata={"model": MODEL, "region": REGION, "metric": "input_audio_tokens"}))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "final"
    assert session.scalar(select(func.count()).select_from(CallCostComponent).where(
        CallCostComponent.provider == "google")) == 1
    assert summary.total_call_cost == Decimal("0.008480000000")


def test_recalculate_sees_unflushed_usage_and_components(call):
    row, summary, session = call
    session.execute(delete(CallAIUsageEvent))
    session.add(CallAIUsageEvent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
        session_index=0, connection_id="pending", event_index=0, model=MODEL,
        region=REGION, input_audio_tokens=10, total_tokens=10, raw_usage={}))
    summary.twilio_duration_seconds = 60
    summary.reconciled_at = AT
    summary.audit_metadata = {"usage_pricing_complete": True}
    session.add(CallCostComponent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
        component_type="voice", provider="twilio", service="voice", accuracy="provider_actual",
        reporting_amount=Decimal("0.008"), cost_basis="gross", idempotency_key="pending-twilio"))
    EconomicsService.recalculate_summary(session, summary)
    assert summary.status == "final"
    assert summary.total_call_cost == Decimal("0.008000000000")


def test_summary_uses_database_precision_of_each_ledger_line(call):
    row, summary, session = call
    for index in (0, 1):
        session.add(CallCostComponent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
            component_type="voice", provider="twilio", service="voice", accuracy="provider_actual",
            reporting_amount=Decimal("0.00100000000049"), cost_basis="gross",
            idempotency_key=f"rounding-{index}"))
    EconomicsService.recalculate_summary(session, summary)
    assert summary.total_call_cost == Decimal("0.002000000000")
    assert summary.total_call_cost == session.scalar(select(func.sum(CallCostComponent.reporting_amount)))


def test_irrecoverable_usage_is_explicit_terminal_partial(call):
    row, summary, session = call
    session.execute(delete(CallAIUsageEvent))
    session.commit()
    assert reconcile.reconcile_call(row.id, client=client()) == "pending"
    assert summary.status == "partial"
    assert summary.next_attempt_at is None
    assert "usage_missing" in summary.audit_metadata["incomplete_reasons"]
    assert summary.total_call_cost == Decimal("0.008000000000")


def test_provider_configuration_error_still_updates_known_costs(call, monkeypatch):
    row, summary, _session = call
    monkeypatch.setattr(reconcile, "_voice_clients", lambda **_kwargs: [])
    monkeypatch.setattr(reconcile, "_twilio_pricing_client", lambda: None)
    monkeypatch.setattr(reconcile, "_twilio_default_client", lambda: None)
    assert reconcile.reconcile_call(row.id) == "error"
    assert summary.total_call_cost == Decimal("0.000480000000")
    assert summary.status == "error"
    assert summary.next_attempt_at is not None


def test_repair_preview_rolls_back_and_apply_is_idempotent(call):
    row, summary, session = call
    # Legacy Twilio-complete summary had no Gemini and a stale zero total.
    summary.twilio_duration_seconds = 60
    summary.reconciled_at = AT
    session.add(CallCostComponent(call_id=row.id, restaurant_id=Config.RESTAURANT_ID,
        component_type="voice", provider="twilio", service="voice", accuracy="provider_actual",
        cost_basis="gross", native_amount=Decimal("0.01"), native_currency="USD",
        reporting_amount=Decimal("0.008"), reporting_currency="EUR",
        idempotency_key="twilio:voice:test"))
    session.commit()
    preview = repair.repair_call(row.id, apply=False, batch_id="preview")
    assert preview["changed"] is True
    session.refresh(summary)
    assert summary.total_call_cost == 0
    assert session.scalar(select(func.count()).select_from(CallCostComponent)) == 1
    first = repair.repair_call(row.id, apply=True, batch_id="first")
    assert first["after"]["summary"]["status"] == "final"
    assert len(summary.audit_metadata["economic_repairs"]) == 1
    second = repair.repair_call(row.id, apply=True, batch_id="second")
    assert second["changed"] is False
    assert len(summary.audit_metadata["economic_repairs"]) == 1
    assert session.scalar(select(func.count()).select_from(CallCostComponent)) == 2


def test_repair_keeps_twilio_404_terminal_but_recovers_gemini(call):
    row, summary, session = call
    summary.last_error = "twilio_call_not_found"
    session.commit()
    repair.repair_call(row.id, apply=True, batch_id="404")
    assert summary.last_error == "twilio_call_not_found"
    assert summary.next_attempt_at is None
    assert summary.total_call_cost == Decimal("0.000480000000")
    assert summary.status == "partial"


def test_repair_rejects_cross_tenant_call(call, monkeypatch):
    row, _summary, _session = call
    monkeypatch.setattr(Config, "RESTAURANT_ID", "caprichos-oviedo")
    with pytest.raises(ValueError, match="configured restaurant"):
        repair.repair_call(row.id, apply=True, batch_id="wrong-tenant")


def test_tariff_specificity_and_historical_effective_dates(call):
    _row, _summary, session = call
    session.execute(delete(PricingCatalog).where(PricingCatalog.model == MODEL))
    session.execute(delete(PricingCatalog).where(PricingCatalog.metric == "test_metric"))
    rates = []
    for model, region, price in ((None, None, 1), (None, REGION, 2), (MODEL, None, 3), (MODEL, REGION, 4)):
        rate = PricingCatalog(provider="google", service="vertex-ai-live", model=model, region=region,
            metric="test_metric", unit="1M_token", unit_rate=price, currency="USD",
            effective_from=AT - timedelta(days=1), source_url="test")
        rates.append(rate)
        session.add(rate)
    session.flush()
    kwargs = dict(provider="google", service="vertex-ai-live", model=MODEL,
        region=REGION, metric="test_metric", at=AT)
    for expected in (4, 3, 2, 1):
        selected = _pricing_row(session, **kwargs)
        assert selected.unit_rate == expected
        session.delete(selected)
        session.flush()
    assert _pricing_row(session, **kwargs) is None
    session.add(PricingCatalog(provider="google", service="vertex-ai-live", model="other-model",
        region=REGION, metric="test_metric", unit="1M_token", unit_rate=99, currency="USD",
        effective_from=AT - timedelta(days=1), source_url="test"))
    expired = PricingCatalog(provider="google", service="vertex-ai-live", model=MODEL,
        region=None, metric="test_metric", unit="1M_token", unit_rate=5, currency="USD",
        effective_from=AT - timedelta(days=2), effective_to=AT, source_url="test")
    session.add(expired)
    session.flush()
    assert _pricing_row(session, **kwargs) is None
    assert _pricing_row(session, **{**kwargs, "at": AT - timedelta(seconds=1)}) is expired
