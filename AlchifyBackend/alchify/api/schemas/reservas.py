"""Schemas de reservas administrativas."""

from __future__ import annotations

from alchify.reservations.observations import normalize_observations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator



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
    pk: int
    id: int
    capacidad: int
    activa: bool = True


class MesaInventarioResponse(MesaResponse):
    ubicacion_id: str


class ReservaCrear(APIModel):
    _normalize_notes = field_validator("observaciones", mode="before")(normalize_observations)

    fecha: str = Field(description="Fecha local del restaurante en formato YYYY-MM-DD")
    hora: str = Field(description="Hora local del restaurante en formato HH:MM")
    personas: int = Field(ge=1)
    nombre: str = Field(min_length=1, max_length=200)
    telefono: str = Field(min_length=1, max_length=80)
    ubicacion_id: str = Field(min_length=1, max_length=80)
    modo_asignacion: Literal["automatica", "manual"] = "automatica"
    mesa_pks: list[int] = Field(default_factory=list)
    observaciones: str | None = Field(default=None, max_length=1000)
    notificar: bool = False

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

    @model_validator(mode="after")
    def validar_asignacion(self) -> "ReservaCrear":
        if len(self.mesa_pks) != len(set(self.mesa_pks)):
            raise ValueError("No se puede seleccionar una mesa más de una vez.")
        if self.modo_asignacion == "manual" and not self.mesa_pks:
            raise ValueError("La asignación manual requiere al menos una mesa.")
        if self.modo_asignacion == "automatica" and self.mesa_pks:
            raise ValueError("La asignación automática no acepta mesas concretas.")
        return self


class OcupacionCrear(APIModel):
    ubicacion_id: str = Field(min_length=1, max_length=80)
    mesa_pks: list[int] = Field(min_length=1, max_length=100)

    @field_validator("mesa_pks")
    @classmethod
    def validar_mesas(cls, value: list[int]) -> list[int]:
        if any(item <= 0 for item in value) or len(value) != len(set(value)):
            raise ValueError("Selecciona mesas válidas sin repetirlas.")
        return value


class ReservaActualizar(APIModel):
    _normalize_notes = field_validator("observaciones", mode="before")(normalize_observations)

    fecha: str | None = Field(default=None, description="Nueva fecha local YYYY-MM-DD")
    hora: str | None = Field(default=None, description="Nueva hora local HH:MM")
    personas: int | None = Field(default=None, ge=1)
    ubicacion_id: str | None = Field(default=None, min_length=1, max_length=80)
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    telefono: str | None = Field(default=None, min_length=1, max_length=80)
    modo_asignacion: Literal["automatica", "manual"] | None = None
    mesa_pks: list[int] | None = None
    observaciones: str | None = Field(default=None, max_length=1000)
    notificar: bool = False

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
        campos = (
            "fecha", "hora", "personas", "ubicacion_id", "nombre", "telefono",
            "modo_asignacion", "mesa_pks",
        )
        nulos_explicitos = [
            campo
            for campo in campos
            if campo in self.model_fields_set and getattr(self, campo) is None
        ]
        if nulos_explicitos:
            raise ValueError(f"Los campos modificables no pueden ser nulos: {', '.join(nulos_explicitos)}.")
        if not (self.model_fields_set & {*campos, "observaciones"}):
            raise ValueError("Debe indicar al menos un campo modificable.")
        if self.mesa_pks is not None and len(self.mesa_pks) != len(set(self.mesa_pks)):
            raise ValueError("No se puede seleccionar una mesa más de una vez.")
        if self.modo_asignacion == "manual" and not self.mesa_pks:
            raise ValueError("La asignación manual requiere al menos una mesa.")
        if self.modo_asignacion == "automatica" and self.mesa_pks:
            raise ValueError("La asignación automática no acepta mesas concretas.")
        return self


class CancelacionReserva(APIModel):
    motivo: str | None = Field(default=None, max_length=500)
    notificar: bool = False


class FinalizacionReserva(APIModel):
    """El instante lo determina el servidor para impedir liberar mesas en el futuro."""


class AvisoCliente(APIModel):
    solicitado: bool
    aceptado: bool
    canal: Literal["whatsapp", "sms"] | None = None
    error: str | None = None


class ReservaResumen(ResponseModel):
    id: int
    tipo: Literal["reserva", "ocupacion_manual"] = "reserva"
    inicio: datetime
    fin: datetime
    fecha_local: str
    hora_local: str
    personas: int
    nombre: str
    telefono: str
    estado: Literal["pendiente", "confirmada", "cancelada", "finalizada"]
    modo_asignacion: Literal["automatica", "manual", "externa"]
    modo_servicio: Literal["complete", "integrated"] = "complete"
    confirmacion_manual: bool = False
    origen: Literal["aplicacion", "voz", "asistente_textual", "whatsapp"]
    finalizada_en: datetime | None = None
    codigo_confirmacion: str | None
    observaciones: str | None = None
    decidida_en: datetime | None = None
    decidida_por_usuario_id: int | None = None
    motivo_decision: str | None = None
    creado_en: datetime
    actualizado_en: datetime
    ubicacion: UbicacionResumen
    mesas: list[MesaResponse] = Field(default_factory=list)


class ReservaDetalle(ReservaResumen):
    capacidad_asignada: int
    saldo_capacidad: int
    aviso_capacidad: bool
    aviso_cliente: AvisoCliente | None = None


class ReservaLista(APIModel):
    items: list[ReservaResumen]
    next_cursor: str | None = None
