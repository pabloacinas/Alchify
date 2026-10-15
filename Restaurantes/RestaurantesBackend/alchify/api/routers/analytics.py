"""API autenticada de analítica operativa."""

from fastapi import APIRouter, Depends, Query

from alchify.analytics import AnalyticsService
from alchify.api.dependencies import UserContext, get_user_context
from alchify.api.schemas.analytics import AnalyticsResponse
from alchify.config import Config
from alchify.reservations.domain import ReservationDomainError


router = APIRouter(prefix="/analitica", tags=["Analítica"])


def require_analytics_mode() -> None:
    if Config.ALCHIFY_MODE != "complete":
        raise ReservationDomainError(
            "funcionalidad_no_disponible",
            "La analítica está disponible en los planes Complete y Enterprise.",
        )


@router.get("", response_model=AnalyticsResponse, dependencies=[Depends(require_analytics_mode)])
def analytics_summary(
    periodo: str = Query(default="semana", pattern="^(hoy|semana|mes)$"),
    offset: int = Query(default=0, ge=-24, le=0),
    context: UserContext = Depends(get_user_context),
) -> dict:
    return AnalyticsService().summary(context.restaurant_id, period=periodo, offset=offset)
