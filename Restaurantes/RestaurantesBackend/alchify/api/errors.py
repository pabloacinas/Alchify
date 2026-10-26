"""Errores públicos y traducción segura de errores de la API."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError

from alchify.reservations.domain import ReservationDomainError
from alchify.auth.service import AuthenticationError
from alchify.pedidos.domain import PedidoError


class ErrorResponse(BaseModel):
    """Forma estable de todos los errores públicos de la API."""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: Any = None


ERROR_RESPONSES = {
    400: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    410: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "details": details}


def _is_api_request(request: Request) -> bool:
    return request.url.path.startswith("/api/v1")


DOMAIN_ERROR_STATUS = {
    "configuracion_cambiada": 409,
    "personas_invalidas": 400,
    "fecha_invalida": 400,
    "fecha_hora_pasada": 400,
    "hora_invalida": 400,
    "hora_fuera_de_horario": 400,
    "ubicacion_obligatoria": 400,
    "ubicacion_no_encontrada": 404,
    "cursor_invalido": 400,
    "rango_invalido": 400,
    "rango_demasiado_amplio": 400,
    "reserva_no_encontrada": 404,
    "notificaciones_no_disponibles": 400,
    "mesas_obligatorias": 400,
    "mesa_no_encontrada": 404,
    "mesa_inactiva": 409,
    "mesa_ubicacion_invalida": 400,
    "numero_mesa_duplicado": 409,
    "numeracion_global_conflicto": 409,
    "cliente_obsoleto": 410,
    "mesa_con_reservas_confirmadas": 409,
    "finalizacion_anticipada": 409,
    "notificacion_no_encontrada": 404,
    "suscripcion_invalida": 400,
    "suscripcion_no_encontrada": 404,
    "plan_no_configurado": 404,
    "sin_disponibilidad": 409,
    "conflicto_concurrencia": 409,
    "estado_no_modificable": 409,
    "decision_ya_realizada": 409,
    "reserva_cambiada": 409,
    "funcionalidad_no_disponible": 403,
    "operacion_no_completada": 409,
    "base_de_datos_no_disponible": 503,
    "documento_no_encontrado": 404,
    "documento_duplicado": 409,
    "documento_invalido": 400,
    "menu_imagen_invalida": 400,
    "menu_transcripcion_invalida": 422,
    "menu_no_reconocible": 422,
    "menu_transcripcion_no_disponible": 503,
    "ajustes_invalidos": 400,
    "plano_invalido": 400,
    "plano_fondo_no_encontrado": 404,
}


async def domain_error_handler(
    request: Request, error: ReservationDomainError
) -> JSONResponse:
    if not _is_api_request(request):
        return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})
    return JSONResponse(
        status_code=DOMAIN_ERROR_STATUS.get(error.code, 500),
        content=error_body(error.code, error.message, error.details),
    )


async def validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    if not _is_api_request(request):
        # This handler is registered globally only to keep FastAPI's normal
        # validation behavior available for existing non-API endpoints.
        return JSONResponse(status_code=422, content={"detail": error.errors()})
    details = [
        {
            "loc": list(item.get("loc", ())),
            "msg": item.get("msg", "Valor no válido."),
            "type": item.get("type", "value_error"),
        }
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=error_body("validacion_invalida", "La petición no es válida.", details),
    )


async def database_error_handler(request: Request, _error: Exception) -> JSONResponse:
    if not _is_api_request(request):
        return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})
    return JSONResponse(
        status_code=503,
        content=error_body(
            "base_de_datos_no_disponible",
            "El servicio de reservas no está disponible.",
        ),
    )


async def authentication_error_handler(request: Request, error: AuthenticationError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content=error_body(error.code, error.message),
        headers={"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None,
    )


def register_exception_handlers(app: Any) -> None:
    """Registra sólo handlers de API sin cambiar los contratos de los webhooks."""

    app.add_exception_handler(ReservationDomainError, domain_error_handler)
    app.add_exception_handler(PedidoError, pedido_error_handler)
    app.add_exception_handler(AuthenticationError, authentication_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(OperationalError, database_error_handler)
    app.add_exception_handler(DBAPIError, database_error_handler)
    app.add_exception_handler(SQLAlchemyError, database_error_handler)
    # ``get_db_session`` uses RuntimeError when DATABASE_URL is absent; it is
    # still a readiness/configuration failure from the API's perspective.
    app.add_exception_handler(RuntimeError, database_error_handler)


async def pedido_error_handler(request: Request, error: PedidoError) -> JSONResponse:
    return JSONResponse(status_code=error.status, content=error_body(error.code, error.message))
