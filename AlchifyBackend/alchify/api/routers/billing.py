"""Lectura del plan comercial y del consumo acumulado."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from alchify.api.dependencies import UserContext, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.billing import BillingConsumptionResponse, BillingPlanResponse
from alchify.billing.service import BillingOverviewService


router = APIRouter(prefix="/cuenta", tags=["Cuenta"])


@router.get(
    "/plan",
    response_model=BillingPlanResponse,
    responses=ERROR_RESPONSES,
    summary="Plan visual del restaurante o pool",
)
def obtener_plan(context: UserContext = Depends(get_user_context)) -> dict:
    return BillingOverviewService().plan(context.restaurant_id)


@router.get(
    "/consumo",
    response_model=BillingConsumptionResponse,
    responses=ERROR_RESPONSES,
    summary="Consumo y coste estimado del ciclo actual",
)
def obtener_consumo(context: UserContext = Depends(get_user_context)) -> dict:
    return BillingOverviewService().consumption(context.restaurant_id)
