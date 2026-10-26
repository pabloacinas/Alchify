"""Lectura del plan comercial y del consumo acumulado."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from alchify_clinics.api.dependencies import UserContext, get_user_context
from alchify_clinics.api.errors import ERROR_RESPONSES
from alchify_clinics.api.schemas.billing import (
    BillingConsumptionResponse,
    BillingPlanResponse,
)
from alchify_clinics.billing.service import BillingOverviewService
from alchify_clinics.billing.cancellation import request_cancellation
from alchify_clinics.api.schemas.billing import BillingCancellationResponse


router = APIRouter(prefix="/cuenta", tags=["Cuenta"])


@router.post(
    "/plan/cancelacion",
    response_model=BillingCancellationResponse,
    responses=ERROR_RESPONSES,
)
def cancelar_plan(context: UserContext = Depends(get_user_context)) -> dict:
    return request_cancellation(
        context.clinic_id, context.subject or "", context.username or ""
    )


@router.get(
    "/plan",
    response_model=BillingPlanResponse,
    responses=ERROR_RESPONSES,
    summary="Plan visual del clinica o pool",
)
def obtener_plan(context: UserContext = Depends(get_user_context)) -> dict:
    return BillingOverviewService().plan(context.clinic_id)


@router.get(
    "/consumo",
    response_model=BillingConsumptionResponse,
    responses=ERROR_RESPONSES,
    summary="Consumo y coste estimado del ciclo actual",
)
def obtener_consumo(context: UserContext = Depends(get_user_context)) -> dict:
    return BillingOverviewService().consumption(context.clinic_id)
