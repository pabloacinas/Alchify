from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from .models import RestaurantProfile, RestaurantSnapshot
from .settings import BACKEND_DIR


class TestDatabase:
    """Gestiona exclusivamente el PostgreSQL local protegido por Settings."""

    def __init__(self, profile: RestaurantProfile, snapshot: RestaurantSnapshot):
        self.profile = profile
        self.snapshot = snapshot

    @staticmethod
    def migrate() -> None:
        environment = os.environ.copy()
        completed = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
            cwd=BACKEND_DIR,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode:
            detail = (completed.stderr or completed.stdout).strip()
            raise RuntimeError(f"No se pudieron aplicar las migraciones: {detail}")

    def reset(self, *, seed_existing_reservation: bool = False) -> dict[str, Any] | None:
        from alchify.database.engine import engine, get_db_session
        from alchify.database.models import (
            Base,
            Mesa,
            Restaurant,
            RestaurantResource,
            RestaurantScheduleException,
            RestaurantSchedulePeriod,
            Ubicacion,
        )

        if engine is None:
            raise RuntimeError("El backend no ha inicializado PostgreSQL.")
        table_names = [table.name for table in reversed(Base.metadata.sorted_tables)]
        quoted = ", ".join(f'"{name}"' for name in table_names)
        with engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))

        with get_db_session() as session:
            restaurant = Restaurant(
                    id=self.profile.restaurant_id,
                    name=self.profile.name,
                    assistant_name="Alchi",
                    timezone=self.snapshot.timezone,
                    language="es-ES",
                    reservation_duration_minutes=60,
                    max_party_size=max(40, max(table.capacidad for table in self.snapshot.tables)),
                    numeracion_por_zona=len({table.id for table in self.snapshot.tables}) < len(self.snapshot.tables),
                    contact_email="realtime-test@invalid.local",
                    initial_greeting=f"Bienvenido a {self.profile.name}.",
                    reservation_farewell="Gracias por reservar. Hasta pronto.",
                    phone_reservation_farewell="La reserva ha quedado confirmada. Hasta pronto.",
                    sms_reservation_template="Reserva {codigo}: {fecha} {hora}, {personas} personas.",
                    sms_cancellation_message="Reserva de {nombre} cancelada.",
                    whatsapp_reservation_template="Reserva {codigo}: {fecha} {hora}, {personas} personas.",
                    active=True,
                )
            session.add(restaurant)
            session.flush()
            session.add_all(
                Ubicacion(restaurant_id=self.profile.restaurant_id, id=item.id, nombre=item.nombre)
                for item in self.snapshot.locations
            )
            session.flush()
            session.add_all(
                Mesa(
                    restaurant_id=self.profile.restaurant_id,
                    id=item.id,
                    ubicacion_id=item.ubicacion_id,
                    capacidad=item.capacidad,
                    activa=item.activa,
                )
                for item in self.snapshot.tables
            )
            session.flush()
            session.add_all(
                RestaurantSchedulePeriod(
                    restaurant_id=self.profile.restaurant_id,
                    weekday=item.weekday,
                    period_type=item.period_type,
                    start_time=datetime.strptime(item.start_time, "%H:%M").time(),
                    end_time=datetime.strptime(item.end_time, "%H:%M").time(),
                )
                for item in self.snapshot.periods
            )
            session.add_all(
                RestaurantScheduleException(
                    restaurant_id=self.profile.restaurant_id,
                    service_date=datetime.fromisoformat(item.service_date).date(),
                    period_type=item.period_type,
                    closed=item.closed,
                    start_time=datetime.strptime(item.start_time, "%H:%M").time() if item.start_time else None,
                    end_time=datetime.strptime(item.end_time, "%H:%M").time() if item.end_time else None,
                )
                for item in self.snapshot.exceptions
            )
            session.add_all(self._resource_rows(RestaurantResource))

        if seed_existing_reservation:
            return self._seed_existing_reservation()
        return None

    def _resource_rows(self, resource_class):
        assets = Path(os.environ["RESTAURANT_ASSETS_DIR"])
        candidates: list[tuple[str, str, str | None, bool]] = []
        prompt = assets / "prompts" / "system.md"
        greeting = assets / "audio" / "greeting.wav"
        if not prompt.is_file() or not greeting.is_file():
            raise RuntimeError("Los assets deben contener prompts/system.md y audio/greeting.wav.")
        candidates.append(("system_prompt", "prompts/system.md", "text/markdown", True))
        instructions = assets / "instructions" / "restaurant.md"
        if instructions.is_file():
            candidates.append(("restaurant_instructions", "instructions/restaurant.md", "text/markdown", False))
        context_dir = assets / "context"
        if context_dir.is_dir():
            for path in sorted(context_dir.iterdir()):
                if path.is_file() and path.suffix.lower() in {".md", ".pdf", ".txt"}:
                    mime = "application/pdf" if path.suffix.lower() == ".pdf" else "text/markdown"
                    candidates.append(("context_document", path.relative_to(assets).as_posix(), mime, False))
        candidates.append(("greeting_audio", "audio/greeting.wav", "audio/wav", True))
        return [
            resource_class(
                restaurant_id=self.profile.restaurant_id,
                resource_type=kind,
                object_path=path,
                content_type=mime,
                required=required,
                enabled=True,
                sort_order=index,
            )
            for index, (kind, path, mime, required) in enumerate(candidates)
        ]

    def _seed_existing_reservation(self) -> dict[str, Any]:
        from alchify.database.repository import PostgresRepository

        kitchen_periods = [period for period in self.snapshot.periods if period.period_type == "kitchen"]
        now = datetime.now(ZoneInfo(self.snapshot.timezone))
        selected = None
        for offset in range(1, 22):
            day = now + timedelta(days=offset)
            matches = [period for period in kitchen_periods if period.weekday == day.weekday()]
            if matches:
                selected = (day.date(), matches[0])
                break
        if selected is None:
            raise RuntimeError("No hay un horario futuro donde sembrar una reserva.")
        day, period = selected
        location = self.snapshot.locations[0]
        table = next((item for item in self.snapshot.tables if item.ubicacion_id == location.id and item.activa), None)
        if table is None:
            raise RuntimeError("No hay mesas activas para sembrar la reserva.")
        code = "RT9001"
        result = PostgresRepository().crear_reserva_confirmada(
            day.isoformat(),
            period.start_time,
            min(2, table.capacidad),
            "Cliente Simulado",
            "600123123",
            code,
            ubicacion_id=location.id,
            origen="voz",
        )
        if not result.get("ok"):
            raise RuntimeError(f"No se pudo sembrar la reserva: {result}")
        return {
            "codigo": code,
            "nombre": "Cliente Simulado",
            "telefono": "600123123",
            "fecha": day.isoformat(),
            "hora": period.start_time,
            "personas": min(2, table.capacidad),
            "ubicacion": location.nombre,
        }

    @staticmethod
    def reservation_snapshot() -> list[dict[str, Any]]:
        from alchify.config import Config
        from alchify.database.engine import get_db_session
        from alchify.database.models import Reserva, ReservaMesa

        with get_db_session() as session:
            reservations = session.execute(
                select(Reserva).where(Reserva.restaurant_id == Config.RESTAURANT_ID).order_by(Reserva.id)
            ).scalars().all()
            assignments = session.execute(
                select(ReservaMesa).where(ReservaMesa.restaurant_id == Config.RESTAURANT_ID)
            ).scalars().all()
        tables_by_reservation: dict[int, list[int]] = {}
        for assignment in assignments:
            tables_by_reservation.setdefault(assignment.reserva_id, []).append(assignment.mesa_pk)
        return [
            {
                "id": item.id,
                "codigo": item.codigo_confirmacion,
                "estado": item.estado,
                "inicio": item.inicio.isoformat(),
                "fin": item.fin.isoformat(),
                "personas": item.personas,
                "nombre": item.nombre,
                "telefono": item.telefono,
                "ubicacion_id": item.ubicacion_id,
                "mesa_pks": sorted(tables_by_reservation.get(item.id, [])),
            }
            for item in reservations
        ]
