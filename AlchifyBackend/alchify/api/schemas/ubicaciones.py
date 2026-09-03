"""Schemas de ubicaciones y mesas de inventario."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .reservas import MesaInventarioResponse


class UbicacionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    mesas: list[MesaInventarioResponse]


class MesaInventarioLista(MesaInventarioResponse):
    """Representación pública de una mesa en el inventario."""


class MesaInventarioCrear(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    capacidad: int = Field(ge=1, le=50)
    ubicacion_id: str = Field(min_length=1, max_length=80)


class MesaInventarioActualizar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    capacidad: int = Field(ge=1, le=50)
    ubicacion_id: str = Field(min_length=1, max_length=80)


class HorarioPeriodoResponse(BaseModel):
    weekday: int = Field(ge=0, le=6)
    period_type: str
    start_time: str
    end_time: str


class HorarioExcepcionResponse(BaseModel):
    service_date: str
    period_type: str
    closed: bool
    start_time: str | None = None
    end_time: str | None = None


class HorarioResponse(BaseModel):
    timezone: str
    reservation_duration_minutes: int = Field(gt=0)
    periods: list[HorarioPeriodoResponse]
    exceptions: list[HorarioExcepcionResponse]
