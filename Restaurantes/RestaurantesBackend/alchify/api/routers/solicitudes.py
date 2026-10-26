"""Bandeja operativa con confirmación manual."""

from datetime import date

from fastapi import APIRouter, Depends, Query

from alchify.api.dependencies import (
    UserContext,
    get_management_service,
    get_user_context,
    require_complete_mode,
)
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.reservas import ReservaDetalle
from alchify.api.schemas.solicitudes import (
    SolicitudActualizar,
    SolicitudAceptacion,
    SolicitudDecision,
    SolicitudLista,
    SolicitudUbicaciones,
)
from alchify.reservations.management_service import ManagementService


router = APIRouter(
    prefix="/solicitudes",
    tags=["Solicitudes"],
    dependencies=[Depends(require_complete_mode)],
)


@router.get("", response_model=SolicitudLista, responses=ERROR_RESPONSES)
def listar_solicitudes(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    estado: str | None = Query(default=None, pattern="^(pendiente|confirmada|cancelada|finalizada)$"),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=100),
    cursor: str | None = Query(default=None, max_length=500),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.listar_solicitudes(
        desde=desde, hasta=hasta, estado=estado, query=q, limit=limit, cursor=cursor,
    )


@router.get("/ubicaciones", response_model=SolicitudUbicaciones, responses=ERROR_RESPONSES)
def listar_ubicaciones_solicitudes(
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return {
        "items": [
            {"id": location["id"], "nombre": location["nombre"]}
            for location in service.listar_ubicaciones()
        ]
    }


@router.get("/{solicitud_id}", response_model=ReservaDetalle, responses=ERROR_RESPONSES)
def obtener_solicitud(
    solicitud_id: int,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.obtener_solicitud(solicitud_id)


@router.patch("/{solicitud_id}", response_model=ReservaDetalle, responses=ERROR_RESPONSES)
def actualizar_solicitud(
    solicitud_id: int,
    payload: SolicitudActualizar,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.actualizar_solicitud(solicitud_id, payload.model_dump(exclude_unset=True))


@router.post("/{solicitud_id}/aceptacion", response_model=ReservaDetalle, responses=ERROR_RESPONSES)
def aceptar_solicitud(
    solicitud_id: int,
    payload: SolicitudAceptacion | None = None,
    context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.decidir_solicitud(
        solicitud_id, aceptar=True, user_id=int(context.subject),
        version_esperada=payload.version_esperada if payload else None,
        reserva=payload.reserva.model_dump() if payload and payload.reserva else None,
    )


@router.post("/{solicitud_id}/rechazo", response_model=ReservaDetalle, responses=ERROR_RESPONSES)
def rechazar_solicitud(
    solicitud_id: int,
    payload: SolicitudDecision | None = None,
    context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.decidir_solicitud(
        solicitud_id, aceptar=False, user_id=int(context.subject), motivo=(payload.motivo if payload else None),
        version_esperada=payload.version_esperada if payload else None,
    )
