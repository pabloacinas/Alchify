"""Rutas de inventario configurado del restaurante."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from alchify.api.dependencies import UserContext, get_management_service, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.ubicaciones import MesaInventarioLista, UbicacionResponse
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
