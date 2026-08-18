"""Rutas de consulta de disponibilidad."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from alchify.api.dependencies import UserContext, get_management_service, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.disponibilidad import DisponibilidadRespuesta
from alchify.reservations.management_service import ManagementService


router = APIRouter(prefix="/disponibilidad", tags=["Disponibilidad"])


@router.get("", response_model=DisponibilidadRespuesta, responses=ERROR_RESPONSES, summary="Consulta disponibilidad y alternativas")
def consultar_disponibilidad(
    fecha: str = Query(description="Fecha local YYYY-MM-DD"),
    hora: str = Query(description="Hora local HH:MM"),
    personas: int = Query(ge=1),
    ubicacion_id: str | None = Query(default=None),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.consultar_disponibilidad(
        fecha=fecha,
        hora=hora,
        personas=personas,
        ubicacion_id=ubicacion_id,
    )
