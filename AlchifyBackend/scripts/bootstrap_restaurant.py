"""Alta idempotente de un restaurante desde un manifiesto JSON.

Uso:
  RESTAURANT_ID=mi-restaurante DATABASE_URL=... python scripts/bootstrap_restaurant.py manifest.json

Los secretos y los objetos de Cloud Storage se provisionan por separado; el
manifiesto solo guarda metadatos y rutas de objetos.
"""

from __future__ import annotations

import argparse
import json
from datetime import time
from pathlib import Path

from sqlalchemy import delete, select

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import (
    Mesa, Restaurant, RestaurantResource, RestaurantScheduleException,
    RestaurantSchedulePeriod, Ubicacion,
)


def _required(data: dict, key: str):
    value = data.get(key)
    if value is None or value == "":
        raise ValueError(f"Falta el campo obligatorio: {key}")
    return value


def bootstrap(manifest: dict) -> None:
    restaurant_id = str(_required(manifest, "id")).strip().lower()
    if restaurant_id != Config.RESTAURANT_ID:
        raise ValueError("El id del manifiesto debe coincidir con RESTAURANT_ID")
    messages = _required(manifest, "messages")
    with get_db_session() as session:
        restaurant = session.execute(
            select(Restaurant).where(Restaurant.id == restaurant_id)
        ).scalar_one_or_none()
        if restaurant is None:
            restaurant = Restaurant(id=restaurant_id)
            session.add(restaurant)
        for field in (
            "name", "assistant_name", "timezone", "language",
            "reservation_duration_minutes", "max_party_size", "contact_email",
        ):
            setattr(restaurant, field, _required(manifest, field))
        if "numeracion_por_zona" in manifest:
            restaurant.numeracion_por_zona = bool(manifest["numeracion_por_zona"])
        restaurant.active = bool(manifest.get("active", True))
        for field in (
            "initial_greeting", "reservation_farewell", "phone_reservation_farewell",
            "sms_reservation_template", "sms_cancellation_message",
            "whatsapp_reservation_template",
        ):
            setattr(restaurant, field, _required(messages, field))

        for item in _required(manifest, "locations"):
            location = session.execute(select(Ubicacion).where(
                Ubicacion.restaurant_id == restaurant_id,
                Ubicacion.id == str(_required(item, "id")),
            )).scalar_one_or_none()
            if location is None:
                location = Ubicacion(restaurant_id=restaurant_id, id=str(item["id"]))
                session.add(location)
            location.nombre = str(_required(item, "name"))
        session.flush()

        for item in _required(manifest, "tables"):
            table = session.execute(select(Mesa).where(
                Mesa.restaurant_id == restaurant_id,
                Mesa.id == int(_required(item, "id")),
                Mesa.ubicacion_id == str(_required(item, "location_id")),
            )).scalar_one_or_none()
            if table is None:
                table = Mesa(restaurant_id=restaurant_id, id=int(item["id"]))
                session.add(table)
            table.ubicacion_id = str(_required(item, "location_id"))
            table.capacidad = int(_required(item, "capacity"))
            table.activa = bool(item.get("active", True))

        # Horarios y recursos se sustituyen como una instantánea coherente.
        session.execute(delete(RestaurantSchedulePeriod).where(RestaurantSchedulePeriod.restaurant_id == restaurant_id))
        session.execute(delete(RestaurantScheduleException).where(RestaurantScheduleException.restaurant_id == restaurant_id))
        session.execute(delete(RestaurantResource).where(RestaurantResource.restaurant_id == restaurant_id))
        for item in _required(manifest, "schedule_periods"):
            session.add(RestaurantSchedulePeriod(
                restaurant_id=restaurant_id,
                weekday=int(_required(item, "weekday")),
                period_type=str(_required(item, "type")),
                start_time=time.fromisoformat(str(_required(item, "start"))),
                end_time=time.fromisoformat(str(_required(item, "end"))),
            ))
        for item in manifest.get("schedule_exceptions", []):
            from datetime import date
            session.add(RestaurantScheduleException(
                restaurant_id=restaurant_id,
                service_date=date.fromisoformat(str(_required(item, "date"))),
                period_type=str(_required(item, "type")),
                closed=bool(item.get("closed", False)),
                start_time=time.fromisoformat(item["start"]) if item.get("start") else None,
                end_time=time.fromisoformat(item["end"]) if item.get("end") else None,
            ))
        for index, item in enumerate(_required(manifest, "resources")):
            session.add(RestaurantResource(
                restaurant_id=restaurant_id,
                resource_type=str(_required(item, "type")),
                object_path=str(_required(item, "object_path")),
                content_type=item.get("content_type"),
                sort_order=int(item.get("sort_order", index)),
                required=bool(item.get("required", False)),
                enabled=bool(item.get("enabled", True)),
                sha256=item.get("sha256"),
            ))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    bootstrap(json.loads(args.manifest.read_text(encoding="utf-8")))
    print(f"Restaurante {Config.RESTAURANT_ID} configurado correctamente.")


if __name__ == "__main__":
    main()
