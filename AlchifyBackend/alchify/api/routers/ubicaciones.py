"""Rutas de inventario configurado del restaurante."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from alchify.api.dependencies import UserContext, get_management_service, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.ubicaciones import (
    MesaInventarioActualizar,
    MesaInventarioCrear,
    MesaInventarioLista,
    UbicacionResponse,
)
from alchify.reservations.management_service import ManagementService


router = APIRouter(tags=["Ubicaciones"])


@router.get("/ubicaciones", response_model=list[UbicacionResponse], responses=ERROR_RESPONSES, summary="Lista ubicaciones y mesas activas")
def listar_ubicaciones(
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> list[dict]:
    return service.listar_ubicaciones()


@router.get("/mesas", response_model=list[MesaInventarioLista], responses=ERROR_RESPONSES, summary="Lista mesas del inventario")
def listar_mesas(
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> list[dict]:
    return service.listar_mesas()


@router.post(
    "/mesas",
    response_model=MesaInventarioLista,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
    summary="Crea una mesa en el inventario",
)
def crear_mesa(
    payload: MesaInventarioCrear,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.crear_mesa(
        mesa_id=payload.id,
        capacidad=payload.capacidad,
        ubicacion_id=payload.ubicacion_id,
    )


@router.patch(
    "/mesas/{mesa_id}",
    response_model=MesaInventarioLista,
    responses=ERROR_RESPONSES,
    summary="Modifica una mesa del inventario",
)
def actualizar_mesa(
    mesa_id: int,
    payload: MesaInventarioActualizar,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.actualizar_mesa(
        mesa_id,
        nuevo_id=payload.id,
        capacidad=payload.capacidad,
        ubicacion_id=payload.ubicacion_id,
    )


@router.delete(
    "/mesas/{mesa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Retira una mesa del inventario",
)
def retirar_mesa(
    mesa_id: int,
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> Response:
    service.retirar_mesa(mesa_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
