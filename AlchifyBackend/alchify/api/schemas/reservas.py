"""Schemas de reservas administrativas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from restaurant.config import MAX_PARTY_SIZE


_FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HORA_RE = re.compile(r"^\d{2}:\d{2}$")


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResponseModel(BaseModel):
    # Los casos de uso pueden conservar campos internos (por ejemplo
    # ``ubicacion_id``) que no forman parte del contrato público.
    model_config = ConfigDict(extra="ignore")


class UbicacionResumen(APIModel):
    id: str
    nombre: str


class MesaResponse(APIModel):
    id: int
    capacidad: int
    activa: bool = True


class MesaInventarioResponse(MesaResponse):
    ubicacion_id: str


class ReservaCrear(APIModel):
    fecha: str = Field(description="Fecha local del restaurante en formato YYYY-MM-DD")
    hora: str = Field(description="Hora local del restaurante en formato HH:MM")
    personas: int = Field(ge=1, le=MAX_PARTY_SIZE)
    nombre: str = Field(min_length=1, max_length=200)
    telefono: str = Field(min_length=1, max_length=80)
    ubicacion_id: str = Field(min_length=1, max_length=80)
    notificar: bool = Field(
        default=False,
        description="Reservado para una futura política de notificaciones; V1 no envía mensajes.",
    )

    @field_validator("fecha")
    @classmethod
    def validar_fecha(cls, value: str) -> str:
        if not _FECHA_RE.fullmatch(value):
            raise ValueError("La fecha debe tener formato YYYY-MM-DD.")
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise ValueError("La fecha no es válida.") from error
        return value

    @field_validator("hora")
    @classmethod
    def validar_hora(cls, value: str) -> str:
        if not _HORA_RE.fullmatch(value):
            raise ValueError("La hora debe tener formato HH:MM.")
        horas, minutos = (int(parte) for parte in value.split(":"))
        if horas > 23 or minutos > 59:
            raise ValueError("La hora no es válida.")
        return value


class ReservaActualizar(APIModel):
    fecha: str | None = Field(default=None, description="Nueva fecha local YYYY-MM-DD")
    hora: str | None = Field(default=None, description="Nueva hora local HH:MM")
    personas: int | None = Field(default=None, ge=1, le=MAX_PARTY_SIZE)
    ubicacion_id: str | None = Field(default=None, min_length=1, max_length=80)
    notificar: bool = Field(
        default=False,
        description="Reservado para una futura política de notificaciones; V1 no envía mensajes.",
    )

    @field_validator("fecha")
    @classmethod
    def validar_fecha(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not _FECHA_RE.fullmatch(value):
            raise ValueError("La fecha debe tener formato YYYY-MM-DD.")
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise ValueError("La fecha no es válida.") from error
        return value

    @field_validator("hora")
    @classmethod
    def validar_hora(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not _HORA_RE.fullmatch(value):
            raise ValueError("La hora debe tener formato HH:MM.")
        horas, minutos = (int(parte) for parte in value.split(":"))
        if horas > 23 or minutos > 59:
            raise ValueError("La hora no es válida.")
        return value

    @model_validator(mode="after")
    def validar_cambios(self) -> "ReservaActualizar":
        campos = ("fecha", "hora", "personas", "ubicacion_id")
        nulos_explicitos = [
            campo
            for campo in campos
            if campo in self.model_fields_set and getattr(self, campo) is None
        ]
        if nulos_explicitos:
            raise ValueError(f"Los campos modificables no pueden ser nulos: {', '.join(nulos_explicitos)}.")
        if all(
            getattr(self, campo) is None
            for campo in campos
        ):
            raise ValueError("Debe indicar al menos un campo modificable.")
        return self


class CancelacionReserva(APIModel):
    motivo: str | None = Field(default=None, max_length=500)
    notificar: bool = Field(
        default=False,
        description="Reservado para una futura política de notificaciones; V1 no envía mensajes.",
    )


class ReservaResumen(ResponseModel):
    id: int
    inicio: datetime
    fin: datetime
    fecha_local: str
    hora_local: str
    personas: int
    nombre: str
    telefono: str
    estado: Literal["confirmada", "cancelada"]
    codigo_confirmacion: str
    ubicacion: UbicacionResumen


class ReservaDetalle(ReservaResumen):
    mesas: list[MesaResponse]
    creado_en: datetime | None = None
    actualizado_en: datetime | None = None


class ReservaLista(APIModel):
    items: list[ReservaResumen]
    next_cursor: str | None = None
