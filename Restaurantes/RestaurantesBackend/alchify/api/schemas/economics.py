"""Contratos HTTP para costes de llamadas."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict


class EconomicsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CallEconomicsResponse(EconomicsModel):
    call_id: int
    restaurant_id: str
    call_sid: str | None
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: Decimal | None
    reporting_currency: str
    voice_direct_cost: Decimal
    linked_messaging_cost: Decimal
    direct_cost: Decimal
    allocated_cost: Decimal
    total_call_cost: Decimal
    interaction_total_cost: Decimal
    reconciled_total_call_cost: Decimal | None
    reconciled_cost_per_minute: Decimal | None
    cost_per_minute: Decimal | None
    status: str
    cost_basis: str
    methodology_version: str
    calculated_at: datetime | None
    reconciled_at: datetime | None
    components: list[dict[str, Any]]
    usage_events: list[dict[str, Any]]


class EconomicsSummaryResponse(EconomicsModel):
    from_date: datetime | None
    to_date: datetime | None
    calls: int
    duration_seconds: Decimal
    total_cost: Decimal
    average_cost_per_call: Decimal | None
    average_cost_per_minute: Decimal | None
    by_provider: dict[str, Decimal]
