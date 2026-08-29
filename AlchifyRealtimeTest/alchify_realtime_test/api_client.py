from __future__ import annotations

from typing import Callable

import httpx

from .models import Location, RestaurantProfile, RestaurantSnapshot, ScheduleException, SchedulePeriod, Table


class RestaurantApiError(RuntimeError):
    pass


class RestaurantApiClient:
    def __init__(self, profile: RestaurantProfile, client_factory: Callable[..., httpx.Client] = httpx.Client):
        self.profile = profile
        self.client_factory = client_factory

    def fetch_snapshot(self, username: str, password: str) -> RestaurantSnapshot:
        base_url = self.profile.api_url.rstrip("/")
        try:
            with self.client_factory(base_url=base_url, timeout=20.0, follow_redirects=True) as client:
                login = client.post(
                    "/api/v1/auth/login",
                    json={"username": username, "password": password, "client_type": "native"},
                )
                login.raise_for_status()
                token = login.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}
                schedule_response = client.get("/api/v1/horario", headers=headers)
                locations_response = client.get("/api/v1/ubicaciones", headers=headers)
                tables_response = client.get("/api/v1/mesas", headers=headers)
                for response in (schedule_response, locations_response, tables_response):
                    response.raise_for_status()
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise RestaurantApiError(f"No se pudo sincronizar la configuración: {error}") from error

        schedule = schedule_response.json()
        locations_raw = locations_response.json()
        tables_raw = tables_response.json()
        snapshot = RestaurantSnapshot(
            timezone=schedule["timezone"],
            periods=[SchedulePeriod.model_validate(item) for item in schedule["periods"]],
            exceptions=[ScheduleException.model_validate(item) for item in schedule["exceptions"]],
            locations=[Location(id=str(item["id"]), nombre=item["nombre"]) for item in locations_raw],
            tables=[Table.model_validate(item) for item in tables_raw],
        )
        self._validate_snapshot(snapshot)
        return snapshot

    @staticmethod
    def _validate_snapshot(snapshot: RestaurantSnapshot) -> None:
        location_ids = {location.id for location in snapshot.locations}
        if not snapshot.locations or not snapshot.tables:
            raise RestaurantApiError("La API no devolvió ubicaciones y mesas.")
        if not any(period.period_type == "kitchen" for period in snapshot.periods):
            raise RestaurantApiError("La API no devolvió ningún periodo de cocina.")
        unknown = {table.ubicacion_id for table in snapshot.tables} - location_ids
        if unknown:
            raise RestaurantApiError("Hay mesas asociadas a ubicaciones desconocidas: " + ", ".join(sorted(unknown)))

