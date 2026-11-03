"""Adaptador CoverManager con transporte HTTP y simulador determinista."""

from __future__ import annotations

import hashlib
import json
import threading
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from typing import Any, Protocol
from urllib.parse import quote
from zoneinfo import ZoneInfo

from alchify.restaurant.runtime import get_restaurant_config

import httpx

from .contract import (
    AvailabilityQuery,
    OperationContext,
    ProviderCapabilities,
    ProviderError,
    ReservationReference,
)


class CoverManagerTransport(Protocol):
    def post(self, path: str, payload: dict[str, Any], *, write: bool = False) -> dict[str, Any]: ...
    def get(self, path: str) -> dict[str, Any]: ...
    def close(self) -> None: ...


class CoverManagerHttpTransport:
    """Transporte sin reintentos de escritura; nunca incluye la API key en URLs."""

    def __init__(self, api_key: str, *, base_url: str = "https://www.covermanager.com", timeout: float = 8.0) -> None:
        self._api_key = api_key
        self._client = httpx.Client(
            base_url=base_url,
            headers={"apikey": api_key, "Content-Type": "application/json"},
            timeout=httpx.Timeout(timeout),
        )

    @staticmethod
    def _http_error(response: httpx.Response) -> ProviderError:
        if response.status_code in {401, 403}:
            return ProviderError("proveedor_no_autorizado", "CoverManager rechazó las credenciales configuradas.")
        if response.status_code == 429:
            return ProviderError("proveedor_limitado", "CoverManager ha limitado temporalmente las solicitudes.")
        return ProviderError("proveedor_no_disponible", "CoverManager no está disponible temporalmente.")

    def post(self, path: str, payload: dict[str, Any], *, write: bool = False) -> dict[str, Any]:
        try:
            response = self._client.post(path, json=payload)
            if response.is_error:
                raise self._http_error(response)
            result = response.json()
        except httpx.TimeoutException as error:
            code = "resultado_incierto" if write else "proveedor_no_disponible"
            message = "CoverManager no confirmó el resultado a tiempo." if write else "CoverManager no respondió a tiempo."
            raise ProviderError(code, message, uncertain=write) from error
        except ProviderError:
            raise
        except (httpx.HTTPError, ValueError) as error:
            raise ProviderError("proveedor_no_disponible", "CoverManager no está disponible temporalmente.") from error
        if not isinstance(result, dict):
            raise ProviderError("respuesta_invalida", "CoverManager devolvió una respuesta no válida.")
        return result

    def get(self, path: str) -> dict[str, Any]:
        # CoverManager documenta la clave dentro de la ruta para GET. La
        # sustitución sucede en el último momento y ningún error expone la URL.
        path = path.replace("{apikey}", quote(self._api_key, safe=""))
        try:
            response = self._client.get(path)
            if response.is_error:
                raise self._http_error(response)
            result = response.json()
        except ProviderError:
            raise
        except (httpx.HTTPError, ValueError) as error:
            raise ProviderError("proveedor_no_disponible", "CoverManager no está disponible temporalmente.") from error
        if not isinstance(result, dict):
            raise ProviderError("respuesta_invalida", "CoverManager devolvió una respuesta no válida.")
        return result

    def close(self) -> None:
        self._client.close()


class CoverManagerMockTransport:
    """API simulada con estado compartido, incluidas reservas externas a Alchify."""

    _lock = threading.RLock()
    _stores: dict[str, dict[str, dict[str, Any]]] = {}
    _sequence = 1000

    def __init__(self, restaurant_slug: str) -> None:
        self.restaurant_slug = restaurant_slug
        with self._lock:
            self._stores.setdefault(restaurant_slug, {})

    def seed(self, reservation: dict[str, Any]) -> None:
        with self._lock:
            self._stores[self.restaurant_slug][str(reservation["id_reserv"])] = deepcopy(reservation)

    def post(self, path: str, payload: dict[str, Any], *, write: bool = False) -> dict[str, Any]:
        with self._lock:
            store = self._stores[self.restaurant_slug]
            if path.endswith("/availability") or path.endswith("/availability_extended"):
                hour = str(payload.get("hour") or "")
                unavailable = hour in {"00:00", "03:00"}
                return {"resp": 1, "availability": not unavailable, "hours": [] if unavailable else [hour]}
            if path.endswith("/get_zones"):
                return {"resp": 1, "zones": [{"id": "main", "name": "Sala"}, {"id": "terrace", "name": "Terraza"}]}
            if path.endswith("/reserv"):
                type(self)._sequence += 1
                external_id = f"CM{type(self)._sequence}"
                item = {**deepcopy(payload), "id_reserv": external_id, "codigo": external_id, "status": 1, "updated_at": datetime.now(timezone.utc).isoformat()}
                store[external_id] = item
                return {"resp": 1, "id_reserv": external_id, "status": 1}
            if path.endswith("/update_reserv"):
                external_id = str(payload.get("id_reserv") or "")
                if external_id not in store:
                    return {"resp": 0, "message": "Reservation not found"}
                store[external_id].update({k: v for k, v in payload.items() if v is not None})
                store[external_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
                return {"resp": 1, "id_reserv": external_id}
            if path.endswith("/cancel_client"):
                external_id = str(payload.get("id_reserv") or "")
                if external_id not in store:
                    return {"resp": 0, "message": "Reservation not found"}
                store[external_id]["status"] = -2
                store[external_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
                return {"resp": 1, "message": "Canceled"}
            if path.endswith("/get_reservs_basic"):
                return {"resp": 1, "reservs": [deepcopy(item) for item in store.values()]}
        return {"resp": 0, "message": "Unsupported mock endpoint"}

    def get(self, path: str) -> dict[str, Any]:
        external_id = path.rstrip("/").split("/")[-1]
        with self._lock:
            item = self._stores[self.restaurant_slug].get(external_id)
            return {"resp": 1, "reserv": deepcopy(item)} if item else {"resp": 0, "message": "Reservation not found"}

    def close(self) -> None:
        return None


class CoverManagerProvider:
    name = "covermanager"

    def __init__(self, restaurant_slug: str, transport: CoverManagerTransport) -> None:
        self.restaurant_slug = restaurant_slug
        self.transport = transport

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(zones=True, provider_sends_receipts=True)

    def _payload(self, values: dict[str, Any]) -> dict[str, Any]:
        return {"restaurant": self.restaurant_slug, **{key: value for key, value in values.items() if value is not None}}

    @staticmethod
    def _require_success(result: dict[str, Any], *, write: bool = False) -> dict[str, Any]:
        status = str(result.get("resp")).lower()
        if status not in {"1", "true"}:
            if write and status not in {"0", "false"}:
                raise ProviderError("respuesta_invalida", "CoverManager no confirmó el resultado.", uncertain=True)
            raise ProviderError("operacion_rechazada", str(result.get("message") or "CoverManager rechazó la operación."), uncertain=False)
        return result

    @staticmethod
    def _version(item: dict[str, Any]) -> str:
        relevant = {key: item.get(key) for key in ("date", "time", "hour", "pax", "people", "status", "extra_zone", "updated_at")}
        return hashlib.sha256(json.dumps(relevant, sort_keys=True, default=str).encode()).hexdigest()[:24]

    @staticmethod
    def _slot(result: dict[str, Any], people: int, hour: str) -> dict[str, Any]:
        """Extrae un slot de las variantes documentadas de availability."""
        availability = result.get("availability")
        if isinstance(availability, bool):
            return {**result, "availability": availability}
        if not isinstance(availability, (dict, list)):
            return {}

        def walk(value: Any, path: tuple[str, ...] = ()) -> dict[str, Any] | None:
            if isinstance(value, dict):
                keys = {str(key) for key in value}
                path_matches = hour in path and (str(people) in path or "people" not in path)
                if "availability" in keys and path_matches:
                    return value
                if str(hour) in value:
                    found = walk(value[str(hour)], (*path, hour))
                    if found is not None:
                        return found
                if str(people) in value:
                    found = walk(value[str(people)], (*path, str(people)))
                    if found is not None:
                        return found
                for key, child in value.items():
                    found = walk(child, (*path, str(key)))
                    if found is not None:
                        return found
            elif isinstance(value, list):
                for child in value:
                    if isinstance(child, dict):
                        child_hour = str(child.get("hour") or child.get("time") or "")
                        child_people = str(child.get("people") or child.get("pax") or "")
                        if child_hour == hour and (not child_people or child_people == str(people)):
                            return child
                    found = walk(child, path)
                    if found is not None:
                        return found
            return None

        return walk(availability) or {}

    def _normalize(self, item: dict[str, Any]) -> dict[str, Any]:
        external_id = str(item.get("id_reserv") or item.get("token") or "")
        status = item.get("status", item.get("estado", 1))
        normalized_status = str(status).casefold()
        if normalized_status in {"-2", "-1", "cancel", "p_cancel", "cancelled", "canceled"}:
            state = "cancelada"
        elif normalized_status in {"1", "2", "confirm", "confirmed", "ok"}:
            state = "confirmada"
        elif normalized_status in {"0", "pending", "p_pending"}:
            state = "pendiente"
        else:
            state = "requiere_accion"
        return {
            "id": external_id,
            "external_id": external_id,
            "provider": self.name,
            "codigo_confirmacion": str(item.get("codigo") or external_id),
            "fecha": str(item.get("date") or ""),
            "fecha_local": str(item.get("date") or ""),
            "hora": str(item.get("time") or item.get("hour") or ""),
            "hora_local": str(item.get("time") or item.get("hour") or ""),
            "personas": int(item.get("pax") or item.get("people") or item.get("for") or 0),
            "nombre": str(item.get("first_name") or item.get("nombre") or item.get("user_name") or "").strip(),
            "telefono": str(item.get("phone") or item.get("telefono") or item.get("user_phone") or ""),
            "ubicacion_id": item.get("extra_zone") or item.get("zone"),
            "estado": state,
            "actualizado_en": self._version(item),
        }

    def check_availability(self, query: AvailabilityQuery, context: OperationContext) -> dict[str, Any]:
        result = self._require_success(self.transport.post("/apiV2/availability_extended", self._payload({
            "date": query.date, "hour": query.time, "number_people": str(query.people),
            "extra_zone": query.zone, "discount": "all", "product_type": "1",
            "show_zones": "1", "show_zones_with_id": "1",
        })))
        slot = self._slot(result, query.people, query.time)
        reservation_type = str(slot.get("type") or result.get("type") or result.get("reservation_type") or "free_reserve").casefold()
        if reservation_type not in {"", "free_reserve", "free", "standard"}:
            return {
                "available": False,
                "status": "requires_action",
                "requires_action": True,
                "reason": "La modalidad disponible requiere condiciones adicionales del restaurante.",
                "alternatives": result.get("hours") or [],
            }
        available = slot.get("availability") is True or query.time in (result.get("hours") or [])
        return {
            "available": available,
            "status": "available" if available else "unavailable",
            "alternatives": result.get("hours") or [],
            "zones": slot.get("zones") or result.get("zones") or [],
        }

    def create_reservation(self, command: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        phone = "".join(char for char in str(command.get("telefono") or "") if char.isdigit())
        if phone.startswith("34") and len(phone) == 11:
            phone = phone[2:]
        result = self._require_success(self.transport.post("/api/reserv/reserv", self._payload({
            "date": command["fecha"], "hour": command["hora"], "people": str(command["personas"]),
            "first_name": command["nombre"], "int_call_code": "34",
            "phone": phone, "source": "Alchify", "commentary": command.get("observaciones") or "",
            "language": "spanish", "extra_zone": command.get("ubicacion_id"), "pending": "0",
            "discount": "0", "not_notify": "0", "ref": context.operation_key,
        }), write=True), write=True)
        external_id = str(result.get("id_reserv") or "")
        if not external_id:
            raise ProviderError("respuesta_invalida", "CoverManager no devolvió el identificador de la reserva.", uncertain=True)
        status = str(result.get("status", "1"))
        requires_action = status not in {"1", "2"}
        return {
            "ok": True,
            "reserva_id": external_id,
            "external_id": external_id,
            "codigo_confirmacion": external_id,
            "provider": self.name,
            "estado": "pendiente" if requires_action else "confirmada",
            "pendiente": requires_action,
            "requires_action": requires_action,
        }

    def search_reservations(self, query: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        today = datetime.now(ZoneInfo(get_restaurant_config().timezone)).date()
        start = str(query.get("fecha") or today.isoformat())
        end = str(query.get("fecha") or (today + timedelta(days=90)).isoformat())
        result = self._require_success(self.transport.post("/api/restaurant/get_reservs_basic", self._payload({
            "date_start": start, "date_end": end, "status": "all_go", "group": "this",
        })))
        raw_items = result.get("reservs") or result.get("reservations") or result.get("data") or []
        phone = "".join(char for char in str(query.get("telefono") or "") if char.isdigit())[-9:]
        name = str(query.get("nombre") or "").casefold().strip()
        items = []
        for raw in raw_items if isinstance(raw_items, list) else []:
            item = self._normalize(raw)
            if item["estado"] == "cancelada":
                continue
            if phone and "".join(char for char in item["telefono"] if char.isdigit())[-9:] != phone:
                continue
            if name and name not in item["nombre"].casefold():
                continue
            items.append(item)
        return {"items": items, "complete": True}

    def get_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any] | None:
        result = self.transport.get(f"/api/restaurant/get_reserv/{{apikey}}/{quote(reference.external_id, safe='')}")
        if str(result.get("resp")) not in {"1", "True", "true"} and result.get("resp") is not True:
            return None
        raw = result.get("reserv") or result.get("data") or result
        return self._normalize(raw) if isinstance(raw, dict) else None

    def update_reservation(self, reference: ReservationReference, changes: dict[str, Any], context: OperationContext) -> dict[str, Any]:
        current = self.get_reservation(reference, context)
        if current is None:
            raise ProviderError("reserva_no_encontrada", "La reserva ya no existe en CoverManager.")
        if current.get("estado") not in {"confirmada", "pendiente"}:
            raise ProviderError(
                "operacion_no_admitida",
                "El estado actual de la reserva requiere gestión directa en CoverManager.",
            )
        expected = changes.get("version_esperada")
        if expected is not None and str(current.get("actualizado_en")) != str(expected):
            raise ProviderError("reserva_cambiada", "La reserva cambió en CoverManager antes de confirmarse.")
        result = self._require_success(self.transport.post("/api/reserv/update_reserv", self._payload({
            "id_reserv": reference.external_id, "date": changes.get("fecha") or current["fecha"],
            "hour": changes.get("hora") or current["hora"], "people": str(changes.get("personas") or current["personas"]),
            "extra": changes.get("ubicacion_id"), "not_notify": "0",
        }), write=True), write=True)
        return {"ok": True, "reserva_id": reference.external_id, "external_id": reference.external_id, "codigo_confirmacion": current["codigo_confirmacion"], "provider": self.name, "response": result}

    def cancel_reservation(self, reference: ReservationReference, context: OperationContext) -> dict[str, Any]:
        current = self.get_reservation(reference, context)
        if current is None:
            raise ProviderError("reserva_no_encontrada", "La reserva ya no existe en CoverManager.")
        if current.get("estado") not in {"confirmada", "pendiente"}:
            raise ProviderError(
                "operacion_no_admitida",
                "El estado actual de la reserva requiere gestión directa en CoverManager.",
            )
        self._require_success(
            self.transport.post(
                "/api/reserv/cancel_client",
                {"id_reserv": reference.external_id, "headerFormat": "1"},
                write=True,
            ),
            write=True,
        )
        return {"ok": True, "status": "cancelada", "external_id": reference.external_id}

    def close(self) -> None:
        self.transport.close()
