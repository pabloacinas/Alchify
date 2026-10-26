"""Consulta autenticada del ledger económico de llamadas."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from alchify_clinics.api.dependencies import UserContext, get_user_context
from alchify_clinics.api.schemas.economics import (
    CallEconomicsResponse,
    EconomicsSummaryResponse,
)
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    CallAIUsageEvent,
    CallCostComponent,
    CallEconomics,
    Llamada,
)


router = APIRouter(prefix="/economia", tags=["Economía"])


def _money(value) -> Decimal:
    return Decimal(str(value or 0))


def _component(row: CallCostComponent) -> dict:
    return {
        "id": row.id,
        "component_type": row.component_type,
        "provider": row.provider,
        "service": row.service,
        "source_reference": row.source_reference,
        "accuracy": row.accuracy,
        "quantity": str(row.quantity) if row.quantity is not None else None,
        "quantity_unit": row.quantity_unit,
        "unit_rate": str(row.unit_rate) if row.unit_rate is not None else None,
        "native_amount": str(row.native_amount)
        if row.native_amount is not None
        else None,
        "native_currency": row.native_currency,
        "reporting_amount": str(row.reporting_amount)
        if row.reporting_amount is not None
        else None,
        "reporting_currency": row.reporting_currency,
        "cost_basis": row.cost_basis,
        "pricing_version": row.pricing_version,
        "observed_at": row.observed_at,
        "raw_metadata": row.raw_metadata,
    }


@router.get("/llamadas/{call_sid}", response_model=CallEconomicsResponse)
def get_call_economics(
    call_sid: str, _context: UserContext = Depends(get_user_context)
) -> dict:
    with get_db_session() as session:
        row = session.execute(
            select(Llamada, CallEconomics)
            .join(
                CallEconomics,
                (CallEconomics.call_id == Llamada.id)
                & (CallEconomics.clinic_id == Llamada.clinic_id),
            )
            .where(
                Llamada.clinic_id == _context.clinic_id, Llamada.call_sid == call_sid
            )
            .order_by(Llamada.id.desc())
            .limit(1)
        ).one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Llamada no encontrada")
        llamada, economics = row
        components = (
            session.execute(
                select(CallCostComponent)
                .where(
                    CallCostComponent.call_id == llamada.id,
                    CallCostComponent.clinic_id == llamada.clinic_id,
                )
                .order_by(CallCostComponent.id)
            )
            .scalars()
            .all()
        )
        usage = (
            session.execute(
                select(CallAIUsageEvent)
                .where(
                    CallAIUsageEvent.call_id == llamada.id,
                    CallAIUsageEvent.clinic_id == llamada.clinic_id,
                )
                .order_by(CallAIUsageEvent.session_index, CallAIUsageEvent.event_index)
            )
            .scalars()
            .all()
        )
        return {
            "call_id": llamada.id,
            "clinic_id": llamada.clinic_id,
            "call_sid": llamada.call_sid,
            "started_at": llamada.iniciada_en,
            "ended_at": llamada.finalizada_en,
            "duration_seconds": economics.twilio_duration_seconds
            or economics.local_duration_seconds,
            "reporting_currency": economics.reporting_currency,
            "voice_direct_cost": economics.voice_direct_cost,
            "linked_messaging_cost": economics.linked_messaging_cost,
            "direct_cost": economics.direct_cost,
            "allocated_cost": economics.allocated_cost,
            "total_call_cost": economics.total_call_cost,
            "interaction_total_cost": economics.interaction_total_cost,
            "reconciled_total_call_cost": economics.reconciled_total_call_cost,
            "reconciled_cost_per_minute": economics.reconciled_cost_per_minute,
            "cost_per_minute": economics.cost_per_minute,
            "status": economics.status,
            "cost_basis": economics.cost_basis,
            "methodology_version": economics.methodology_version,
            "calculated_at": economics.calculated_at,
            "reconciled_at": economics.reconciled_at,
            "components": [_component(component) for component in components],
            "usage_events": [
                {
                    "id": event.id,
                    "session_index": event.session_index,
                    "connection_id": event.connection_id,
                    "event_index": event.event_index,
                    "model": event.model,
                    "region": event.region,
                    "observed_at": event.observed_at,
                    "input_text_tokens": event.input_text_tokens,
                    "output_text_tokens": event.output_text_tokens,
                    "input_audio_tokens": event.input_audio_tokens,
                    "output_audio_tokens": event.output_audio_tokens,
                    "input_video_tokens": event.input_video_tokens,
                    "output_video_tokens": event.output_video_tokens,
                    "cached_tokens": event.cached_tokens,
                    "tool_use_prompt_tokens": event.tool_use_prompt_tokens,
                    "thoughts_tokens": event.thoughts_tokens,
                    "total_tokens": event.total_tokens,
                    "raw_usage": event.raw_usage,
                }
                for event in usage
            ],
        }


@router.get("/resumen", response_model=EconomicsSummaryResponse)
def get_economics_summary(
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
    _context: UserContext = Depends(get_user_context),
) -> dict:
    with get_db_session() as session:
        query = select(CallEconomics).where(
            CallEconomics.clinic_id == _context.clinic_id
        )
        if from_date is not None:
            query = query.where(CallEconomics.created_at >= from_date)
        if to_date is not None:
            query = query.where(CallEconomics.created_at < to_date)
        rows = session.execute(query).scalars().all()
        components_query = select(CallCostComponent).where(
            CallCostComponent.clinic_id == _context.clinic_id
        )
        if from_date is not None:
            components_query = components_query.where(
                CallCostComponent.calculated_at >= from_date
            )
        if to_date is not None:
            components_query = components_query.where(
                CallCostComponent.calculated_at < to_date
            )
        components = session.execute(components_query).scalars().all()
    durations = sum(
        (
            _money(row.twilio_duration_seconds or row.local_duration_seconds)
            for row in rows
        ),
        Decimal("0"),
    )
    total = sum((_money(row.total_call_cost) for row in rows), Decimal("0"))
    by_provider: dict[str, Decimal] = {}
    for component in components:
        if component.reporting_amount is not None:
            by_provider[component.provider] = by_provider.get(
                component.provider, Decimal("0")
            ) + _money(component.reporting_amount)
    return {
        "from_date": from_date,
        "to_date": to_date,
        "calls": len(rows),
        "duration_seconds": durations,
        "total_cost": total,
        "average_cost_per_call": total / len(rows) if rows else None,
        "average_cost_per_minute": total / (durations / Decimal("60"))
        if durations > 0
        else None,
        "by_provider": by_provider,
    }
