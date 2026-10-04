"""Rutas de consulta de disponibilidad."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from alchify.api.dependencies import UserContext, get_management_service, get_user_context, require_complete_mode
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.disponibilidad import DisponibilidadMesasRespuesta, DisponibilidadRespuesta
from alchify.reservations.management_service import ManagementService


router = APIRouter(prefix="/disponibilidad", tags=["Disponibilidad"], dependencies=[Depends(require_complete_mode)])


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


@router.get("/mesas/ahora", response_model=DisponibilidadMesasRespuesta, responses=ERROR_RESPONSES, summary="Consulta la ocupación actual de las mesas")
def consultar_ocupacion_actual(
    ubicacion_id: str = Query(),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.consultar_disponibilidad_mesas(
        fecha="", hora="", ubicacion_id=ubicacion_id, solo_instante=True, ahora=True,
    )


@router.get("/mesas", response_model=DisponibilidadMesasRespuesta, responses=ERROR_RESPONSES, summary="Consulta cada mesa y su reserva conflictiva")
def consultar_disponibilidad_mesas(
    fecha: str = Query(description="Fecha local YYYY-MM-DD"),
    hora: str = Query(description="Hora local HH:MM"),
    ubicacion_id: str = Query(),
    exclude_reserva_id: int | None = Query(default=None, ge=1),
    solo_instante: bool = Query(
        default=False,
        description="Si es true, muestra la ocupación exacta en la hora indicada sin proyectar la duración de una nueva reserva.",
    ),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.consultar_disponibilidad_mesas(
        fecha=fecha,
        hora=hora,
        ubicacion_id=ubicacion_id,
        exclude_reserva_id=exclude_reserva_id,
        solo_instante=solo_instante,
    )
