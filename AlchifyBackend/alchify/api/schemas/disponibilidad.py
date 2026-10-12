"""Schemas del endpoint de disponibilidad."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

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


class ReservaConflictiva(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reserva_id: int
    tipo: Literal["reserva", "ocupacion_manual"] = "reserva"
    nombre: str
    telefono: str
    inicio: datetime
    fin: datetime
    personas: int
    codigo_confirmacion: str


class MesaDisponibilidad(MesaResponse):
    ubicacion_id: str
    disponible: bool
    ocupada_en_hora_consultada: bool
    sillas_ocupadas: int = Field(default=0, ge=0)
    conflicto: ReservaConflictiva | None = None


class DisponibilidadMesasRespuesta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inicio: datetime
    fin: datetime
    fecha_local: str
    hora_local: str
    ubicacion: UbicacionResumen
    mesas: list[MesaDisponibilidad]
