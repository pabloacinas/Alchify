"""Tipos y errores del dominio de reservas administrativas.

Este módulo no conoce FastAPI, Pydantic ni códigos HTTP. La capa de
transporte traduce estos comandos y errores al contrato público de la API.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .observations import UNSET


class ReservationDomainError(Exception):
    """Error de negocio estable que la capa de transporte puede traducir."""

    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


@dataclass(frozen=True)
class CreateReservationCommand:
    fecha: str
    hora: str
    personas: int
    nombre: str
    telefono: str
    ubicacion_id: str
    modo_asignacion: str = "automatica"
    mesa_pks: tuple[int, ...] = ()
    observaciones: str | None = None
    origen: str = "aplicacion"
    notificar: bool = False


@dataclass(frozen=True)
class UpdateReservationCommand:
    fecha: str | None = None
    hora: str | None = None
    personas: int | None = None
    ubicacion_id: str | None = None
    nombre: str | None = None
    telefono: str | None = None
    observaciones: Any = UNSET
    modo_asignacion: str | None = None
    mesa_pks: tuple[int, ...] | None = None
    notificar: bool = False


@dataclass(frozen=True)
class CancelReservationCommand:
    motivo: str | None = None
    notificar: bool = False


@dataclass(frozen=True)
class FinishReservationCommand:
    finalizada_en: datetime | None = None
