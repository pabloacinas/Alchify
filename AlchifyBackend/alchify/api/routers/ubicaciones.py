"""Rutas de inventario configurado del restaurante."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status, File, Form, UploadFile, Query
from pydantic import ValidationError

from alchify.api.dependencies import UserContext, get_management_service, get_user_context, require_complete_mode
from alchify.api.errors import ERROR_RESPONSES
from alchify.api.schemas.planos import PlanoGuardar, PlanoResponse
from alchify.api.schemas.ubicaciones import (
    HorarioResponse,
    MesaInventarioActualizar,
    MesaInventarioCrear,
    MesaInventarioLista,
    UbicacionResponse,
)
from alchify.restaurant.runtime import get_restaurant_config
from alchify.reservations.management_service import ManagementService
from alchify.restaurant import floor_plans
from alchify.reservations.domain import ReservationDomainError


router = APIRouter(tags=["Ubicaciones"])


@router.get("/ubicaciones/{ubicacion_id}/plano", response_model=PlanoResponse, responses=ERROR_RESPONSES)
def obtener_plano(ubicacion_id: str, _mode=Depends(require_complete_mode), _context=Depends(get_user_context)):
    return floor_plans.get_plan(ubicacion_id)


@router.put("/ubicaciones/{ubicacion_id}/plano", response_model=PlanoResponse, responses=ERROR_RESPONSES)
def guardar_plano(
    ubicacion_id: str, datos: str = Form(..., max_length=250_000), imagen: UploadFile | None = File(None),
    _mode=Depends(require_complete_mode), _context=Depends(get_user_context),
):
    try:
        payload = PlanoGuardar.model_validate_json(datos)
    except ValidationError as error:
        raise ReservationDomainError("plano_invalido", "Los datos del plano no son válidos.") from error
    raw = None
    if imagen is not None:
        raw = imagen.file.read(floor_plans.MAX_IMAGE_BYTES + 1)
    return floor_plans.save_plan(ubicacion_id, payload, raw)


@router.get("/ubicaciones/{ubicacion_id}/plano/fondo", responses=ERROR_RESPONSES)
def obtener_fondo_plano(ubicacion_id: str, version: int | None = Query(None, ge=0), _mode=Depends(require_complete_mode), _context=Depends(get_user_context)):
    raw, content_type = floor_plans.get_background(ubicacion_id, version)
    return Response(raw, media_type=content_type, headers={"Cache-Control": "private, no-store"})


@router.get("/horario", response_model=HorarioResponse, responses=ERROR_RESPONSES, summary="Horario operativo del restaurante")
def obtener_horario(_context: UserContext = Depends(get_user_context)) -> dict:
    config = get_restaurant_config()
    return {
        "timezone": config.timezone,
        "reservation_duration_minutes": config.reservation_duration_minutes,
        "periods": [
            {"weekday": item.weekday, "period_type": item.period_type, "start_time": item.start_time.strftime("%H:%M"), "end_time": item.end_time.strftime("%H:%M")}
            for item in config.schedule_periods
        ],
        "exceptions": [
            {"service_date": item.service_date.isoformat(), "period_type": item.period_type, "closed": item.closed, "start_time": item.start_time.strftime("%H:%M") if item.start_time else None, "end_time": item.end_time.strftime("%H:%M") if item.end_time else None}
            for item in config.schedule_exceptions
        ],
    }


@router.get("/ubicaciones", response_model=list[UbicacionResponse], responses=ERROR_RESPONSES, summary="Lista ubicaciones y mesas activas")
def listar_ubicaciones(
    _mode: None = Depends(require_complete_mode),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> list[dict]:
    return service.listar_ubicaciones()


@router.get("/mesas", response_model=list[MesaInventarioLista], responses=ERROR_RESPONSES, summary="Lista mesas del inventario")
def listar_mesas(
    _mode: None = Depends(require_complete_mode),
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
    _mode: None = Depends(require_complete_mode),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> dict:
    return service.crear_mesa(
        mesa_id=payload.id,
        capacidad=payload.capacidad,
        ubicacion_id=payload.ubicacion_id,
    )


@router.patch(
    "/mesas/por-pk/{mesa_id}",
    response_model=MesaInventarioLista,
    responses=ERROR_RESPONSES,
    summary="Modifica una mesa del inventario",
)
def actualizar_mesa(
    mesa_id: int,
    payload: MesaInventarioActualizar,
    _mode: None = Depends(require_complete_mode),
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
    "/mesas/por-pk/{mesa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ERROR_RESPONSES,
    summary="Retira una mesa del inventario",
)
def retirar_mesa(
    mesa_id: int,
    _mode: None = Depends(require_complete_mode),
    _context: UserContext = Depends(get_user_context),
    service: ManagementService = Depends(get_management_service),
) -> Response:
    service.retirar_mesa(mesa_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/mesas/{mesa_id}", responses=ERROR_RESPONSES)
@router.delete("/mesas/{mesa_id}", responses=ERROR_RESPONSES)
def mesa_ruta_obsoleta(mesa_id: int, _context=Depends(get_user_context)):
    raise ReservationDomainError("cliente_obsoleto", "Actualiza la aplicación para gestionar mesas mediante su PK.")
