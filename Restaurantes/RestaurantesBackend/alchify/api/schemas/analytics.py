"""Contratos HTTP para la analítica de negocio del restaurante."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AnalyticsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyticsChannel(AnalyticsModel):
    origen: str
    reservas: int
    personas: int


class AnalyticsActivity(AnalyticsModel):
    reservas_recibidas: int
    personas_recibidas: int
    cancelaciones: int
    modificaciones: int
    reservas_alchify: int
    canales: list[AnalyticsChannel]


class AnalyticsComparison(AnalyticsModel):
    reservas_recibidas: float | None
    personas_recibidas: float | None
    cancelaciones: float | None
    llamadas: float | None
    reservas_alchify: float | None


class AnalyticsTimelinePoint(AnalyticsModel):
    clave: str
    etiqueta: str
    reservas: int
    personas: int


class AnalyticsPeakDay(AnalyticsModel):
    fecha: str
    reservas: int
    personas: int


class AnalyticsPeakTime(AnalyticsModel):
    hora: str
    reservas: int
    personas: int


class AnalyticsZone(AnalyticsModel):
    ubicacion_id: str
    nombre: str
    reservas: int
    personas: int


class AnalyticsServiceSummary(AnalyticsModel):
    reservas_programadas: int
    personas_programadas: int
    tamano_medio_grupo: float
    clientes_distintos: int
    clientes_recurrentes: int
    dia_punta: AnalyticsPeakDay | None
    hora_punta: AnalyticsPeakTime | None
    evolucion: list[AnalyticsTimelinePoint]
    zonas: list[AnalyticsZone]


class AnalyticsCallStatus(AnalyticsModel):
    estado: str
    total: int


class AnalyticsCalls(AnalyticsModel):
    total: int
    total_anterior: int
    minutos_atendidos: float
    duracion_media_segundos: float
    reservas_creadas: int
    modificaciones: int
    cancelaciones: int
    transferidas: int
    fuera_de_horario: int
    conversion_reserva: float
    estados: list[AnalyticsCallStatus]


class AnalyticsResponse(AnalyticsModel):
    periodo: Literal["hoy", "semana", "mes"]
    offset: int
    timezone: str
    desde: datetime
    hasta: datetime
    etiqueta: str
    actividad: AnalyticsActivity
    comparacion: AnalyticsComparison
    servicio: AnalyticsServiceSummary
    llamadas: AnalyticsCalls
    insights: list[str]
