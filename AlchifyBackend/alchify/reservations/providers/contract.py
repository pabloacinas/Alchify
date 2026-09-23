"""Contrato estable entre los canales conversacionales y un motor de reservas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    availability: bool = True
    create: bool = True
    search: bool = True
    update: bool = True
    cancel: bool = True
    zones: bool = False
    provider_sends_receipts: bool = False


@dataclass(frozen=True, slots=True)
class ReservationReference:
    provider: str
    external_id: str
    public_code: str | None = None
    local_id: int | None = None


@dataclass(frozen=True, slots=True)
class OperationContext:
    restaurant_id: str
    channel: str
    conversation_id: str | None = None
    operation_key: str | None = None


@dataclass(frozen=True, slots=True)
class AvailabilityQuery:
    date: str
    time: str
    people: int
    zone: str | None = None


class ProviderError(RuntimeError):
    """Error normalizado que nunca expone credenciales ni payloads remotos."""

    def __init__(self, code: str, message: str, *, uncertain: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.uncertain = uncertain


@runtime_checkable
class ReservationProvider(Protocol):
    name: str

    def capabilities(self) -> ProviderCapabilities: ...
    def check_availability(self, query: AvailabilityQuery, context: OperationContext) -> dict[str, Any]: ...
    def create_reservation(self, command: dict[str, Any], context: OperationContext) -> dict[str, Any]: ...
    def search_reservations(self, query: dict[str, Any], context: OperationContext) -> dict[str, Any]: ...
    def get_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any] | None: ...
    def update_reservation(self, reference: ReservationReference, changes: dict[str, Any], context: OperationContext) -> dict[str, Any]: ...
    def cancel_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any]: ...
    def close(self) -> None: ...
