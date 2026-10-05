"""Adaptador del motor PostgreSQL histórico al contrato de proveedores."""

from __future__ import annotations

from typing import Any

from alchify.config import Config
from alchify.reservations.policy import requires_restaurant_confirmation

from .contract import AvailabilityQuery, OperationContext, ProviderCapabilities, ReservationReference


class AlchifyReservationProvider:
    name = "alchify"

    def __init__(self, repository) -> None:
        self.repository = repository

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(provider_sends_receipts=False, zones=True)

    def check_availability(self, query: AvailabilityQuery, context: OperationContext) -> dict[str, Any]:
        if requires_restaurant_confirmation(context.channel):
            return {"available": True, "status": "request", "alternatives": []}
        tables = self.repository.encontrar_combinacion_mesas_disponibles(
            query.date, query.time, query.people, ubicacion_id=query.zone
        )
        alternatives = [] if tables else self.repository.buscar_huecos_alternativos(
            query.date, query.time, query.people, ubicacion_id=query.zone
        )
        return {"available": bool(tables), "status": "available" if tables else "unavailable", "alternatives": alternatives}

    def create_reservation(self, command: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        method = self.repository.crear_solicitud_pendiente if requires_restaurant_confirmation(context.channel) else self.repository.crear_reserva_confirmada
        return method(
            command["fecha"], command["hora"], command["personas"], command["nombre"],
            command["telefono"], command.get("codigo_confirmacion"),
            ubicacion_id=command.get("ubicacion_id"), origen=command.get("origen", context.channel),
            **({"observaciones": command["observaciones"]} if command.get("observaciones") else {}),
        )

    def search_reservations(self, query: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        if query.get("telefono"):
            items = self.repository.obtener_reservas_activas_por_telefono(query["telefono"])
        elif query.get("nombre"):
            items = self.repository.obtener_reservas_por_nombre(query["nombre"])
        else:
            items = self.repository.buscar_reservas_activas(**query)
        return {"items": items, "complete": True}

    def get_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any] | None:
        if reference.local_id is not None:
            return self.repository.obtener_reserva_por_id(reference.local_id)
        return self.repository.obtener_reserva_por_codigo(reference.public_code or reference.external_id)

    def update_reservation(self, reference: ReservationReference, changes: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        reservation_id = reference.local_id if reference.local_id is not None else int(reference.external_id)
        return self.repository.modificar_reserva_confirmada(
            reservation_id, changes.get("fecha"), changes.get("hora"), changes.get("personas"),
            changes.get("codigo_confirmacion"), nueva_ubicacion=changes.get("ubicacion_id"),
            origen=context.channel, version_esperada=changes.get("version_esperada"),
            **({"observaciones": changes["observaciones"]} if "observaciones" in changes else {}),
        )

    def cancel_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any]:
        reservation_id = reference.local_id if reference.local_id is not None else int(reference.external_id)
        result = self.repository.cancelar_reserva(reservation_id, origen=context.channel)
        return {"ok": result == "cancelada", "status": result}

    def close(self) -> None:
        return None
