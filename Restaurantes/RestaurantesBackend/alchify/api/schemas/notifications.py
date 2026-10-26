"""Contrato público del centro de notificaciones y push."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class NotificationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NotificationItem(NotificationModel):
    id: int
    entidad_actual: dict[str, Any] | None = None
    pedido_id: int | None = None
    tipo_gestion: Literal["reserva", "pedido"] = "reserva"
    reserva_id: int | None
    tipo: Literal["alta", "modificacion", "cancelacion", "solicitud", "aceptacion", "rechazo", "enviado", "listo_para_recoger"]
    origen: Literal["aplicacion", "voz", "asistente_textual", "whatsapp"]
    datos: dict[str, Any]
    creada_en: datetime
    leida: bool
    leida_en: datetime | None


class NotificationList(NotificationModel):
    items: list[NotificationItem]
    next_cursor: str | None


class NotificationCount(NotificationModel):
    no_leidas: int


class MarkAllResult(NotificationModel):
    marcadas: int


class PushConfiguration(NotificationModel):
    enabled: bool
    sound: bool
    vapid_public_key: str = ""


class PushConfigurationUpdate(NotificationModel):
    enabled: bool
    sound: bool = True


class PushSubscriptionCreate(NotificationModel):
    platform: Literal["web", "expo"]
    endpoint: str = Field(min_length=1, max_length=4096)
    p256dh: str | None = Field(default=None, max_length=2048)
    auth: str | None = Field(default=None, max_length=2048)

    @model_validator(mode="after")
    def validate_web_keys(self) -> "PushSubscriptionCreate":
        if self.platform == "web" and (not self.p256dh or not self.auth):
            raise ValueError("La suscripción web requiere p256dh y auth.")
        return self


class PushSubscriptionResult(NotificationModel):
    id: int
    platform: Literal["web", "expo"]
    active: bool


class PushSubscriptionStatus(NotificationModel):
    id: int | None = None
    platform: Literal["web", "expo"]
    registered: bool
    enabled: bool


class DispatchResult(NotificationModel):
    claimed: int
    sent: int
    retried: int
    dead: int
