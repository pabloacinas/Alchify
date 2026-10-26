"""Endpoint privado para Cloud Scheduler o ejecución operativa de la cola."""

import secrets

from fastapi import APIRouter, Header, HTTPException, Query

from alchify_clinics.api.schemas.notifications import DispatchResult
from alchify_clinics.config import Config
from alchify_clinics.notifications.service import NotificationService
from alchify_clinics.economics.reconcile import reconcile_due


router = APIRouter(prefix="/internal/v1", tags=["Interno"], include_in_schema=False)


@router.post("/notificaciones/despachar", response_model=DispatchResult)
def dispatch_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    authorization: str | None = Header(default=None),
) -> dict:
    expected = f"Bearer {Config.INTERNAL_DISPATCH_SECRET}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return NotificationService().dispatch_pending(limit=limit)


@router.post("/economia/reconciliar")
def reconcile_economics(
    limit: int = Query(default=50, ge=1, le=200),
    authorization: str | None = Header(default=None),
) -> dict:
    expected = f"Bearer {Config.INTERNAL_DISPATCH_SECRET}"
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return reconcile_due(limit=limit)
