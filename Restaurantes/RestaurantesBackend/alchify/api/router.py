"""Agregador de rutas HTTP versionadas."""

from fastapi import APIRouter

from .routers import analytics, auth, billing, disponibilidad, economics, notifications, reservas, settings, solicitudes, ubicaciones


from .routers import pedidos

api_router = APIRouter(prefix="/api/v1", tags=["API v1"])
api_router.include_router(auth.router)
api_router.include_router(pedidos.router)
api_router.include_router(billing.router)
api_router.include_router(analytics.router)
api_router.include_router(reservas.router)
api_router.include_router(solicitudes.router)
api_router.include_router(disponibilidad.router)
api_router.include_router(notifications.router)
api_router.include_router(ubicaciones.router)
api_router.include_router(economics.router)
api_router.include_router(settings.router)
