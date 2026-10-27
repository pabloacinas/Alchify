"""Rutas autenticadas del centro de notificaciones."""

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from alchify.api.dependencies import UserContext, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.notifications import (
    MarkAllResult,
    NotificationCount,
    NotificationList,
    PushConfiguration,
    PushConfigurationUpdate,
    PushSubscriptionCreate,
    PushSubscriptionResult,
    PushSubscriptionStatus,
)
from alchify.config import Config
from alchify.notifications.service import NotificationService


router = APIRouter(prefix="/notificaciones", tags=["Notificaciones"])


def _user_id(context: UserContext) -> int:
    return int(context.subject or 0)


@router.get("", response_model=NotificationList, responses=ERROR_RESPONSES)
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    solo_accionables: bool = False,
    tipo_gestion: Literal["reserva", "pedido"] | None = None,
    cursor: str | None = Query(default=None, max_length=500),
    context: UserContext = Depends(get_user_context),
) -> dict:
    return NotificationService().list(_user_id(context), limit=limit, cursor=cursor,
                                      solo_accionables=solo_accionables, tipo_gestion=tipo_gestion)


@router.get("/conteo", response_model=NotificationCount, responses=ERROR_RESPONSES)
def unread_count(
    tipo_gestion: Literal["reserva", "pedido"] | None = None,
    context: UserContext = Depends(get_user_context),
) -> dict:
    return {"no_leidas": NotificationService().unread_count(_user_id(context), tipo_gestion=tipo_gestion)}


@router.post("/lectura-todas", response_model=MarkAllResult, responses=ERROR_RESPONSES)
def mark_all_read(context: UserContext = Depends(get_user_context)) -> dict:
    return {"marcadas": NotificationService().mark_all_read(_user_id(context))}


@router.post("/{notification_id}/lectura", status_code=status.HTTP_204_NO_CONTENT, responses=ERROR_RESPONSES)
def mark_read(notification_id: int, context: UserContext = Depends(get_user_context)) -> Response:
    NotificationService().mark_read(_user_id(context), notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/configuracion", response_model=PushConfiguration, responses=ERROR_RESPONSES)
def get_configuration(context: UserContext = Depends(get_user_context)) -> dict:
    result = NotificationService().get_settings(_user_id(context))
    return {**result, "vapid_public_key": Config.VAPID_PUBLIC_KEY}


@router.put("/configuracion", response_model=PushConfiguration, responses=ERROR_RESPONSES)
def update_configuration(
    payload: PushConfigurationUpdate,
    context: UserContext = Depends(get_user_context),
) -> dict:
    result = NotificationService().update_settings(
        _user_id(context), enabled=payload.enabled, sound=payload.sound
    )
    return {**result, "vapid_public_key": Config.VAPID_PUBLIC_KEY}


@router.get("/suscripciones/estado", response_model=PushSubscriptionStatus, responses=ERROR_RESPONSES)
def subscription_status(
    platform: str = Query(pattern="^(web|expo)$"),
    endpoint: str = Query(min_length=1, max_length=4096),
    context: UserContext = Depends(get_user_context),
) -> dict:
    return NotificationService().subscription_status(
        _user_id(context), platform=platform, endpoint=endpoint
    )


@router.post("/suscripciones", response_model=PushSubscriptionResult, status_code=201, responses=ERROR_RESPONSES)
def subscribe(
    payload: PushSubscriptionCreate,
    context: UserContext = Depends(get_user_context),
) -> dict:
    return NotificationService().subscribe(
        _user_id(context),
        platform=payload.platform,
        endpoint=payload.endpoint,
        p256dh=payload.p256dh,
        auth=payload.auth,
    )


@router.delete("/suscripciones/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERROR_RESPONSES)
def unsubscribe(subscription_id: int, context: UserContext = Depends(get_user_context)) -> Response:
    NotificationService().unsubscribe(_user_id(context), subscription_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
