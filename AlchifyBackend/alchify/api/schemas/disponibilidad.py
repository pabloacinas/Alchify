"""Schemas del endpoint de disponibilidad."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .reservas import MesaResponse, UbicacionResumen


class DisponibilidadRespuesta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    disponible: bool
    inicio: datetime
    fin: datetime
    fecha_local: str
    hora_local: str
    personas: int
    ubicacion: UbicacionResumen | None = None
    mesas: list[MesaResponse]
    alternativas: list[str] = Field(default_factory=list)
