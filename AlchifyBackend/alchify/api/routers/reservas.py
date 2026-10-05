"""Rutas HTTP de reservas; sólo adaptan HTTP a casos de uso."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status

from alchify.api.dependencies import UserContext, get_management_service, get_user_context, require_complete_mode
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.reservas import (
    CancelacionReserva,
    FinalizacionReserva,
    OcupacionCrear,
    ReservaActualizar,
    ReservaCrear,
    ReservaDetalle,
    ReservaLista,
)
from alchify.reservations.domain import (
    CancelReservationCommand,
    CreateReservationCommand,
    FinishReservationCommand,
    UpdateReservationCommand,
)
from alchify.reservations.management_service import ManagementService


router = APIRouter(prefix="/reservas", tags=["Reservas"], dependencies=[Depends(require_complete_mode)])


@router.get("", response_model=ReservaLista, responses=ERROR_RESPONSES, summary="Lista reservas administrativas")
def listar_reservas(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    estado: str | None = Query(default=None, pattern="^(confirmada|cancelada|finalizada)$"),
    ubicacion_id: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=500),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.listar_reservas(
        desde=desde,
        hasta=hasta,
        estado=estado,
        ubicacion_id=ubicacion_id,
        query=q,
        limit=limit,
        cursor=cursor,
    )


@router.post("/ocupacion", response_model=ReservaDetalle, status_code=status.HTTP_201_CREATED, responses=ERROR_RESPONSES, summary="Ocupa mesas desde ahora sin datos de cliente")
def ocupar_mesas(
    payload: OcupacionCrear,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.ocupar_mesas(ubicacion_id=payload.ubicacion_id, mesa_pks=payload.mesa_pks)


@router.get("/{reserva_id}", response_model=ReservaDetalle, responses=ERROR_RESPONSES, summary="Obtiene el detalle de una reserva")
def obtener_reserva(
    reserva_id: int,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.obtener_reserva(reserva_id)


@router.post("", response_model=ReservaDetalle, status_code=status.HTTP_201_CREATED, responses=ERROR_RESPONSES, summary="Crea una reserva")
def crear_reserva(
    payload: ReservaCrear,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.crear_reserva(
        CreateReservationCommand(
            fecha=payload.fecha,
            hora=payload.hora,
            personas=payload.personas,
            nombre=payload.nombre,
            telefono=payload.telefono,
            ubicacion_id=payload.ubicacion_id,
            modo_asignacion=payload.modo_asignacion,
            mesa_pks=tuple(payload.mesa_pks),
            observaciones=payload.observaciones,
            notificar=payload.notificar,
        )
    )


@router.patch("/{reserva_id}", response_model=ReservaDetalle, responses=ERROR_RESPONSES, summary="Modifica una reserva")
def modificar_reserva(
    reserva_id: int,
    payload: ReservaActualizar,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    cambios = payload.model_dump(exclude_unset=True)
    if "mesa_pks" in cambios:
        cambios["mesa_pks"] = tuple(cambios["mesa_pks"])
    return service.modificar_reserva(
        reserva_id,
        UpdateReservationCommand(**cambios),
    )


@router.post("/{reserva_id}/cancelacion", response_model=ReservaDetalle, responses=ERROR_RESPONSES, summary="Cancela una reserva")
def cancelar_reserva(
    reserva_id: int,
    payload: CancelacionReserva | None = None,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    cancelacion = payload or CancelacionReserva()
    return service.cancelar_reserva(
        reserva_id,
        CancelReservationCommand(
            motivo=cancelacion.motivo,
            notificar=cancelacion.notificar,
        ),
    )


@router.post("/{reserva_id}/finalizacion", response_model=ReservaDetalle, responses=ERROR_RESPONSES, summary="Finaliza una reserva y libera sus mesas")
def finalizar_reserva(
    reserva_id: int,
    _payload: FinalizacionReserva | None = None,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.finalizar_reserva(reserva_id, FinishReservationCommand())
