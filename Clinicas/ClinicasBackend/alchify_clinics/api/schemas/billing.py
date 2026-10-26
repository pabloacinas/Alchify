"""Contrato público del plan y su consumo informativo."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BillingMember(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clinic_id: str
    name: str


class BillingSubscriptionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    display_name: str
    starts_on: date
    billing_interval_months: int = Field(ge=1)
    cycle_start: date
    cycle_end: date
    next_charge_on: date | None
    status: Literal[
        "active", "cancellation_scheduled", "cancelled", "inactive"
    ] = "active"
    payment_provider: str = "local"
    payment_status: str | None = None
    cancellation_effective_at: datetime | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    shared_pool: bool
    members: list[BillingMember]


class BillingPlanComponentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str
    description: str | None = None
    fixed_fee: float = Field(ge=0)
    meter_code: str | None = None
    included_units: int | float = Field(ge=0)
    unit_label: str | None = None
    overage_unit_price: float = Field(ge=0)
    is_addon: bool


class BillingPlanDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str | None = None
    currency: str
    monthly_fixed_amount: float = Field(ge=0)
    cycle_fixed_amount: float = Field(ge=0)
    components: list[BillingPlanComponentResponse]


class BillingPlanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    informational_only: bool
    subscription: BillingSubscriptionSummary
    plan: BillingPlanDetail


class BillingMeterResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str
    unit_label: str
    used: int | float = Field(ge=0)
    included: int | float = Field(ge=0)
    remaining: int | float = Field(ge=0)
    overage: int | float = Field(ge=0)
    overage_unit_price: float = Field(ge=0)
    overage_amount: float = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class BillingMemberUsage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clinic_id: str
    name: str
    usage: dict[str, int | float]


class BillingConsumptionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    informational_only: bool
    display_name: str
    currency: str
    cycle_start: date
    cycle_end: date
    next_charge_on: date | None
    status: str = "active"
    cancellation_effective_at: datetime | None = None
    billing_interval_months: int = Field(ge=1)
    shared_pool: bool
    fixed_amount: float = Field(ge=0)
    variable_amount: float = Field(ge=0)
    current_total: float = Field(ge=0)
    meters: list[BillingMeterResponse]
    members: list[BillingMemberUsage]


class BillingCancellationResponse(BaseModel):
    effective_at: datetime
    status: Literal["scheduled", "pending_sync", "cancelled"]
    operation_id: str | None = None
