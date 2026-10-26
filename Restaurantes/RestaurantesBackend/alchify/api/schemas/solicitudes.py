"""Contrato HTTP de la bandeja de solicitudes con confirmación manual."""

from __future__ import annotations

from alchify.reservations.observations import normalize_observations

import re
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from .reservas import APIModel, ReservaCrear, ReservaDetalle, UbicacionResumen


_FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HORA_RE = re.compile(r"^\d{2}:\d{2}$")


class SolicitudActualizar(APIModel):
    _normalize_notes = field_validator("observaciones", mode="before")(normalize_observations)

    fecha: str | None = None
    hora: str | None = None
    personas: int | None = Field(default=None, ge=1)
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    telefono: str | None = Field(default=None, min_length=1, max_length=80)
    ubicacion_id: str | None = Field(default=None, min_length=1, max_length=80)
    observaciones: str | None = Field(default=None, max_length=1000)

    @field_validator("fecha")
    @classmethod
    def validar_fecha(cls, value: str | None) -> str | None:
        if value is not None:
            if not _FECHA_RE.fullmatch(value):
                raise ValueError("La fecha debe tener formato YYYY-MM-DD.")
            datetime.strptime(value, "%Y-%m-%d")
        return value

    @field_validator("hora")
    @classmethod
    def validar_hora(cls, value: str | None) -> str | None:
        if value is not None:
            if not _HORA_RE.fullmatch(value):
                raise ValueError("La hora debe tener formato HH:MM.")
            datetime.strptime(value, "%H:%M")
        return value

    @model_validator(mode="after")
    def contiene_cambios(self) -> "SolicitudActualizar":
        if not self.model_fields_set:
            raise ValueError("Debe indicar al menos un campo modificable.")
        for field in self.model_fields_set - {"observaciones"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} no puede ser nulo.")
        return self


class SolicitudDecision(APIModel):
    version_esperada: datetime | None = None
    motivo: str | None = Field(default=None, max_length=500)


class SolicitudAceptacion(APIModel):
    # Comparte las validaciones del formulario de una reserva normal.
    reserva: ReservaCrear | None = None
    version_esperada: datetime | None = None


class SolicitudLista(APIModel):
    items: list[ReservaDetalle]
    next_cursor: str | None = None


class SolicitudUbicaciones(APIModel):
    items: list[UbicacionResumen]
