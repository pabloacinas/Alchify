"""Proveedores intercambiables para los flujos conversacionales de reservas."""

from .contract import (
    AvailabilityQuery,
    OperationContext,
    ProviderCapabilities,
    ProviderError,
    ReservationProvider,
    ReservationReference,
)
from .factory import build_reservation_provider

__all__ = [
    "AvailabilityQuery",
    "OperationContext",
    "ProviderCapabilities",
    "ProviderError",
    "ReservationProvider",
    "ReservationReference",
    "build_reservation_provider",
]
