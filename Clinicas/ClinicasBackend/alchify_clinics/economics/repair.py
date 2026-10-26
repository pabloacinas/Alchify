"""Audited repair of persisted usage and summaries, without provider calls."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import CallCostComponent, CallEconomics, Llamada
from .reconcile import finish_reconciliation
from .service import EconomicsService, METHODOLOGY_VERSION, economic_diagnostic


SUMMARY_FIELDS = (
    "voice_direct_cost",
    "linked_messaging_cost",
    "direct_cost",
    "allocated_cost",
    "total_call_cost",
    "interaction_total_cost",
    "cost_per_minute",
    "reconciled_total_call_cost",
    "reconciled_cost_per_minute",
    "status",
    "last_error",
)
COMPONENT_FIELDS = (
    "id",
    "provider",
    "service",
    "component_type",
    "accuracy",
    "cost_basis",
    "quantity",
    "quantity_unit",
    "unit_rate",
    "native_amount",
    "native_currency",
    "reporting_amount",
    "reporting_currency",
    "pricing_version",
    "observed_at",
    "idempotency_key",
)


def _value(value):
    return str(value) if isinstance(value, (Decimal, datetime)) else value


def _snapshot(session, summary):
    if summary is None:
        return None
    session.flush()
    session.refresh(summary)
    components = (
        session.execute(
            select(CallCostComponent)
            .where(
                CallCostComponent.call_id == summary.call_id,
                CallCostComponent.clinic_id == summary.clinic_id,
            )
            .order_by(CallCostComponent.id)
            .execution_options(populate_existing=True)
        )
        .scalars()
        .all()
    )
    return {
        "summary": {key: _value(getattr(summary, key)) for key in SUMMARY_FIELDS},
        "components": [
            {key: _value(getattr(row, key)) for key in COMPONENT_FIELDS}
            for row in components
        ],
        "incomplete_reasons": (summary.audit_metadata or {}).get(
            "incomplete_reasons", []
        ),
    }


def repair_call(call_id: int, *, apply: bool, batch_id: str) -> dict:
    """One atomic transaction per call; previews roll back all changes."""
    with get_db_session() as session:
        llamada = session.execute(
            select(Llamada)
            .where(
                Llamada.id == call_id,
                Llamada.clinic_id == Config.CLINIC_ID,
                Llamada.finalizada_en.is_not(None),
            )
            .with_for_update()
        ).scalar_one_or_none()
        if llamada is None:
            raise ValueError("Finished call not found in configured clinic")
        summary = session.execute(
            select(CallEconomics)
            .where(
                CallEconomics.call_id == call_id,
                CallEconomics.clinic_id == Config.CLINIC_ID,
            )
            .with_for_update()
        ).scalar_one_or_none()
        before = _snapshot(session, summary)
        if summary is None:
            summary = CallEconomics(
                call_id=call_id,
                clinic_id=Config.CLINIC_ID,
                methodology_version=METHODOLOGY_VERSION,
                local_duration_seconds=Decimal(
                    str(
                        max(
                            0,
                            (
                                llamada.finalizada_en - llamada.iniciada_en
                            ).total_seconds(),
                        )
                    )
                ),
                audit_metadata={},
                runtime_snapshot={"backfill": True, "source": "llamadas"},
            )
            session.add(summary)
            session.flush()
        # Previous reconciled_at means the old reconciler verified Twilio
        # main/children prices. Otherwise require the provider job to verify.
        audit = dict(summary.audit_metadata or {})
        if summary.last_error in {"twilio_call_not_found", "call_sid_missing"}:
            provider_reasons = [summary.last_error]
        elif not llamada.call_sid:
            provider_reasons = ["call_sid_missing"]
        elif "provider_incomplete_reasons" in audit:
            provider_reasons = list(audit["provider_incomplete_reasons"])
        else:
            provider_reasons = (
                [] if summary.reconciled_at else ["provider_reconciliation_required"]
            )
        EconomicsService.price_saved_usage(session, summary, llamada.finalizada_en)
        finish_reconciliation(session, summary, provider_reasons)
        after = _snapshot(session, summary)
        changed = before != after
        result = {
            "clinic_id": Config.CLINIC_ID,
            "call_id": call_id,
            "batch_id": batch_id,
            "applied": apply,
            "changed": changed,
            "before": before,
            "after": after,
        }
        if apply and changed:
            audit = dict(summary.audit_metadata or {})
            history = list(audit.get("economic_repairs") or [])
            history.append(
                {
                    "batch_id": batch_id,
                    "at": datetime.now(timezone.utc).isoformat(),
                    "source": "call_ai_usage_events_normalized_deltas",
                    "before": before,
                    "after": after,
                }
            )
            summary.audit_metadata = {**audit, "economic_repairs": history}
        if not apply:
            session.rollback()
    economic_diagnostic(
        "call_economics_repair",
        clinic_id=Config.CLINIC_ID,
        call_id=call_id,
        batch_id=batch_id,
        applied=apply,
        changed=changed,
        status=after["summary"]["status"],
        reasons=after["incomplete_reasons"],
    )
    return result


def repair_batch(
    *, apply: bool = False, limit: int = 200, after_call_id: int = 0, batch_id: str
) -> dict:
    with get_db_session() as session:
        ids = (
            session.execute(
                select(Llamada.id)
                .where(
                    Llamada.clinic_id == Config.CLINIC_ID,
                    Llamada.finalizada_en.is_not(None),
                    Llamada.id > after_call_id,
                )
                .order_by(Llamada.id)
                .limit(max(1, min(limit, 200)))
            )
            .scalars()
            .all()
        )
    results = [repair_call(call_id, apply=apply, batch_id=batch_id) for call_id in ids]
    return {
        "batch_id": batch_id,
        "clinic_id": Config.CLINIC_ID,
        "applied": apply,
        "processed": len(results),
        "changed": sum(row["changed"] for row in results),
        "after_call_id": ids[-1] if ids else after_call_id,
        "calls": results,
    }
