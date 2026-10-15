"""Selección centralizada del provider; los canales no conocen marcas externas."""

from __future__ import annotations

from functools import lru_cache

from alchify.config import Config
from alchify.database.repository import PostgresRepository

from .alchify import AlchifyReservationProvider
from .contract import ProviderError, ReservationProvider
from .covermanager import CoverManagerHttpTransport, CoverManagerMockTransport, CoverManagerProvider


@lru_cache(maxsize=1)
def _build_integrated_provider() -> ReservationProvider:
    if Config.INTEGRATED_PROVIDER != "covermanager":
        raise ProviderError("proveedor_no_configurado", "El proveedor integrado no está soportado.")
    if Config.COVERMANAGER_TRANSPORT == "mock":
        transport = CoverManagerMockTransport(Config.COVERMANAGER_RESTAURANT_SLUG)
    elif Config.COVERMANAGER_TRANSPORT == "http":
        transport = CoverManagerHttpTransport(Config.COVERMANAGER_API_KEY)
    else:
        raise ProviderError("transporte_no_configurado", "El transporte de CoverManager no está soportado.")
    return CoverManagerProvider(Config.COVERMANAGER_RESTAURANT_SLUG, transport)


def build_reservation_provider(repository=None) -> ReservationProvider:
    if Config.ALCHIFY_MODE != "integrated":
        return AlchifyReservationProvider(repository or PostgresRepository())
    return _build_integrated_provider()


def close_integrated_provider() -> None:
    if _build_integrated_provider.cache_info().currsize:
        _build_integrated_provider().close()
        _build_integrated_provider.cache_clear()
