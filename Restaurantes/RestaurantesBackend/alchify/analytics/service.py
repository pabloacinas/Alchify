"""Agregaciones de negocio para la pantalla de Analítica.

La actividad se calcula desde ``notification_events`` para conservar el momento
real en el que una reserva se crea, modifica o cancela. La carga de servicio se
calcula desde ``reservas.inicio`` para responder a una pregunta distinta: qué
volumen de trabajo tiene el restaurante en el periodo seleccionado.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from alchify.database.engine import get_db_session
from alchify.database.models import (
    CallEconomics,
    Llamada,
    NotificationEvent,
    Reserva,
    Restaurant,
    RestaurantScheduleException,
    RestaurantSchedulePeriod,
    Ubicacion,
)


PERIODS = {"hoy", "semana", "mes"}
AUTOMATED_ORIGINS = {"voz", "whatsapp", "asistente_textual"}
ACTIVE_RESERVATION_STATES = {"confirmada", "finalizada"}
MONTH_NAMES = (
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def _month_start(base: date, offset: int) -> date:
    month_index = base.year * 12 + (base.month - 1) + offset
    year, zero_month = divmod(month_index, 12)
    return date(year, zero_month + 1, 1)


def _period_bounds(period: str, offset: int, local_now: datetime) -> tuple[datetime, datetime]:
    if period == "hoy":
        start_date = local_now.date() + timedelta(days=offset)
        end_date = start_date + timedelta(days=1)
    elif period == "semana":
        monday = local_now.date() - timedelta(days=local_now.weekday())
        start_date = monday + timedelta(weeks=offset)
        end_date = start_date + timedelta(days=7)
    elif period == "mes":
        start_date = _month_start(local_now.date(), offset)
        end_date = _month_start(local_now.date(), offset + 1)
    else:
        raise ValueError(f"Periodo no soportado: {period}")
    return (
        datetime.combine(start_date, time.min, tzinfo=local_now.tzinfo),
        datetime.combine(end_date, time.min, tzinfo=local_now.tzinfo),
    )


def _change(current: int | float, previous: int | float) -> float | None:
    if previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def _duration_seconds(call: Llamada, economics: CallEconomics | None) -> float:
    if economics is not None:
        measured = economics.twilio_duration_seconds or economics.local_duration_seconds
        if measured is not None:
            return max(0.0, float(measured))
    if call.finalizada_en is not None:
        return max(0.0, (call.finalizada_en - call.iniciada_en).total_seconds())
    return 0.0


def _time_in_window(value: time, start: time, end: time) -> bool:
    if start < end:
        return start <= value < end
    if start > end:
        return value >= start or value < end
    return True


class AnalyticsService:
    def summary(
        self,
        restaurant_id: str,
        *,
        period: str = "semana",
        offset: int = 0,
        now: datetime | None = None,
    ) -> dict:
        if period not in PERIODS:
            raise ValueError("period debe ser hoy, semana o mes")
        if offset > 0 or offset < -24:
            raise ValueError("offset debe estar entre -24 y 0")

        instant = now or datetime.now(timezone.utc)
        with get_db_session() as session:
            restaurant = session.execute(
                select(Restaurant).where(Restaurant.id == restaurant_id)
            ).scalar_one()
            local_tz = ZoneInfo(restaurant.timezone)
            local_now = instant.astimezone(local_tz)
            local_start, local_end = _period_bounds(period, offset, local_now)
            previous_local_start, previous_local_end = _period_bounds(period, offset - 1, local_now)
            start = local_start.astimezone(timezone.utc)
            end = local_end.astimezone(timezone.utc)
            previous_start = previous_local_start.astimezone(timezone.utc)
            previous_end = previous_local_end.astimezone(timezone.utc)

            events = session.execute(
                select(NotificationEvent).where(
                    NotificationEvent.restaurant_id == restaurant_id,
                    NotificationEvent.created_at >= start,
                    NotificationEvent.created_at < end,
                ).order_by(NotificationEvent.created_at)
            ).scalars().all()
            previous_events = session.execute(
                select(NotificationEvent).where(
                    NotificationEvent.restaurant_id == restaurant_id,
                    NotificationEvent.created_at >= previous_start,
                    NotificationEvent.created_at < previous_end,
                )
            ).scalars().all()

            reservations = session.execute(
                select(Reserva).where(
                    Reserva.restaurant_id == restaurant_id,
                    Reserva.tipo == "reserva",
                    Reserva.inicio >= start,
                    Reserva.inicio < end,
                    Reserva.estado.in_(ACTIVE_RESERVATION_STATES),
                ).order_by(Reserva.inicio)
            ).scalars().all()

            calls = session.execute(
                select(Llamada).where(
                    Llamada.restaurant_id == restaurant_id,
                    Llamada.iniciada_en >= start,
                    Llamada.iniciada_en < end,
                ).order_by(Llamada.iniciada_en)
            ).scalars().all()
            previous_calls = session.execute(
                select(Llamada).where(
                    Llamada.restaurant_id == restaurant_id,
                    Llamada.iniciada_en >= previous_start,
                    Llamada.iniciada_en < previous_end,
                )
            ).scalars().all()

            call_ids = [int(item.id) for item in calls]
            economics_rows = []
            call_events = []
            if call_ids:
                economics_rows = session.execute(
                    select(CallEconomics).where(
                        CallEconomics.restaurant_id == restaurant_id,
                        CallEconomics.call_id.in_(call_ids),
                    )
                ).scalars().all()
                call_events = session.execute(
                    select(NotificationEvent).where(
                        NotificationEvent.restaurant_id == restaurant_id,
                        NotificationEvent.source_call_id.in_(call_ids),
                    )
                ).scalars().all()

            locations = session.execute(
                select(Ubicacion).where(Ubicacion.restaurant_id == restaurant_id)
            ).scalars().all()
            schedule_periods = session.execute(
                select(RestaurantSchedulePeriod).where(
                    RestaurantSchedulePeriod.restaurant_id == restaurant_id,
                    RestaurantSchedulePeriod.period_type == "opening",
                )
            ).scalars().all()
            schedule_exceptions = session.execute(
                select(RestaurantScheduleException).where(
                    RestaurantScheduleException.restaurant_id == restaurant_id,
                    RestaurantScheduleException.period_type == "opening",
                )
            ).scalars().all()

            current_phones = sorted({item.telefono_normalizado for item in reservations if item.telefono_normalizado})
            prior_phones: set[str] = set()
            if current_phones:
                prior_phones = set(session.execute(
                    select(Reserva.telefono_normalizado).where(
                        Reserva.restaurant_id == restaurant_id,
                        Reserva.tipo == "reserva",
                        Reserva.telefono_normalizado.in_(current_phones),
                        Reserva.inicio < start,
                        Reserva.estado.in_(ACTIVE_RESERVATION_STATES),
                    ).distinct()
                ).scalars().all())

        current_activity = self._activity(events)
        previous_activity = self._activity(previous_events)
        economics_by_call = {int(row.call_id): row for row in economics_rows}
        service = self._service(period, local_start, local_end, reservations, local_tz, locations, prior_phones)
        calls_summary = self._calls(
            calls,
            previous_calls,
            economics_by_call,
            call_events,
            local_tz,
            schedule_periods,
            schedule_exceptions,
        )

        comparison = {
            "reservas_recibidas": _change(current_activity["reservas_recibidas"], previous_activity["reservas_recibidas"]),
            "personas_recibidas": _change(current_activity["personas_recibidas"], previous_activity["personas_recibidas"]),
            "cancelaciones": _change(current_activity["cancelaciones"], previous_activity["cancelaciones"]),
            "llamadas": _change(len(calls), len(previous_calls)),
            "reservas_alchify": _change(current_activity["reservas_alchify"], previous_activity["reservas_alchify"]),
        }
        insights = self._insights(current_activity, service, calls_summary)

        return {
            "periodo": period,
            "offset": offset,
            "timezone": restaurant.timezone,
            "desde": local_start,
            "hasta": local_end,
            "etiqueta": self._period_label(period, local_start, local_end),
            "actividad": current_activity,
            "comparacion": comparison,
            "servicio": service,
            "llamadas": calls_summary,
            "insights": insights,
        }

    @staticmethod
    def _activity(events: list[NotificationEvent]) -> dict:
        new_events = [event for event in events if event.event_type in {"alta", "aceptacion"}]
        channels: dict[str, dict[str, int]] = defaultdict(lambda: {"reservas": 0, "personas": 0})
        for event in new_events:
            people = int((event.snapshot or {}).get("personas") or 0)
            channels[(event.snapshot or {}).get("origen_reserva", event.origin)]["reservas"] += 1
            channels[(event.snapshot or {}).get("origen_reserva", event.origin)]["personas"] += people
        return {
            "reservas_recibidas": len(new_events),
            "personas_recibidas": sum(int((event.snapshot or {}).get("personas") or 0) for event in new_events),
            "cancelaciones": sum(1 for event in events if event.event_type == "cancelacion"),
            "modificaciones": sum(1 for event in events if event.event_type == "modificacion"),
            "reservas_alchify": sum(1 for event in new_events if (event.snapshot or {}).get("origen_reserva", event.origin) in AUTOMATED_ORIGINS),
            "canales": [
                {"origen": origin, "reservas": values["reservas"], "personas": values["personas"]}
                for origin, values in sorted(channels.items(), key=lambda item: (-item[1]["reservas"], item[0]))
            ],
        }

    @staticmethod
    def _service(
        period: str,
        local_start: datetime,
        local_end: datetime,
        reservations: list[Reserva],
        local_tz: ZoneInfo,
        locations: list[Ubicacion],
        prior_phones: set[str],
    ) -> dict:
        daily: dict[date, dict[str, int]] = defaultdict(lambda: {"reservas": 0, "personas": 0})
        time_slots: dict[str, dict[str, int]] = defaultdict(lambda: {"reservas": 0, "personas": 0})
        zones: dict[str, dict[str, int]] = defaultdict(lambda: {"reservas": 0, "personas": 0})
        names = {item.id: item.nombre for item in locations}

        for reservation in reservations:
            local = reservation.inicio.astimezone(local_tz)
            daily[local.date()]["reservas"] += 1
            daily[local.date()]["personas"] += int(reservation.personas)
            slot = local.strftime("%H:%M")
            time_slots[slot]["reservas"] += 1
            time_slots[slot]["personas"] += int(reservation.personas)
            zones[reservation.ubicacion_id]["reservas"] += 1
            zones[reservation.ubicacion_id]["personas"] += int(reservation.personas)

        timeline = []
        if period == "hoy":
            for slot, values in sorted(time_slots.items()):
                timeline.append({"clave": slot, "etiqueta": slot, **values})
        else:
            current = local_start.date()
            while current < local_end.date():
                values = daily[current]
                timeline.append({"clave": current.isoformat(), "etiqueta": current.isoformat(), **values})
                current += timedelta(days=1)

        peak_day = None
        if daily:
            value = max(daily.items(), key=lambda item: (item[1]["personas"], item[1]["reservas"], item[0]))
            peak_day = {"fecha": value[0].isoformat(), **value[1]}
        peak_time = None
        if time_slots:
            value = max(time_slots.items(), key=lambda item: (item[1]["personas"], item[1]["reservas"], item[0]))
            peak_time = {"hora": value[0], **value[1]}

        total_people = sum(int(item.personas) for item in reservations)
        unique_customers = {item.telefono_normalizado for item in reservations if item.telefono_normalizado}
        return {
            "reservas_programadas": len(reservations),
            "personas_programadas": total_people,
            "tamano_medio_grupo": round(total_people / len(reservations), 1) if reservations else 0.0,
            "clientes_distintos": len(unique_customers),
            "clientes_recurrentes": len(unique_customers & prior_phones),
            "dia_punta": peak_day,
            "hora_punta": peak_time,
            "evolucion": timeline,
            "zonas": [
                {
                    "ubicacion_id": location_id,
                    "nombre": names.get(location_id, location_id),
                    "reservas": values["reservas"],
                    "personas": values["personas"],
                }
                for location_id, values in sorted(zones.items(), key=lambda item: (-item[1]["personas"], item[0]))
            ],
        }

    @classmethod
    def _calls(
        cls,
        calls: list[Llamada],
        previous_calls: list[Llamada],
        economics_by_call: dict[int, CallEconomics],
        call_events: list[NotificationEvent],
        local_tz: ZoneInfo,
        schedule_periods: list[RestaurantSchedulePeriod],
        schedule_exceptions: list[RestaurantScheduleException],
    ) -> dict:
        durations = [_duration_seconds(call, economics_by_call.get(int(call.id))) for call in calls]
        states: dict[str, int] = defaultdict(int)
        for call in calls:
            states[call.estado] += 1

        phone_new = {event.reservation_id for event in call_events if event.event_type in {"alta", "aceptacion"} and event.reservation_id is not None}
        modifications = sum(1 for event in call_events if event.event_type == "modificacion")
        cancellations = sum(1 for event in call_events if event.event_type == "cancelacion")
        outside_hours = sum(
            1
            for call in calls
            if not cls._is_open(call.iniciada_en.astimezone(local_tz), schedule_periods, schedule_exceptions)
        )
        total_seconds = sum(durations)
        return {
            "total": len(calls),
            "total_anterior": len(previous_calls),
            "minutos_atendidos": round(total_seconds / 60, 1),
            "duracion_media_segundos": round(total_seconds / len(calls), 1) if calls else 0.0,
            "reservas_creadas": len(phone_new),
            "modificaciones": modifications,
            "cancelaciones": cancellations,
            "transferidas": states.get("transferida", 0),
            "fuera_de_horario": outside_hours,
            "conversion_reserva": round(len(phone_new) / len(calls) * 100, 1) if calls else 0.0,
            "estados": [
                {"estado": state, "total": total}
                for state, total in sorted(states.items(), key=lambda item: (-item[1], item[0]))
            ],
        }

    @staticmethod
    def _is_open(
        local_dt: datetime,
        periods: list[RestaurantSchedulePeriod],
        exceptions: list[RestaurantScheduleException],
    ) -> bool:
        date_exceptions = [item for item in exceptions if item.service_date == local_dt.date()]
        if date_exceptions:
            if any(item.closed for item in date_exceptions):
                return False
            return any(
                item.start_time is not None
                and item.end_time is not None
                and _time_in_window(local_dt.time(), item.start_time, item.end_time)
                for item in date_exceptions
            )

        today_periods = [item for item in periods if item.weekday == local_dt.weekday()]
        if any(_time_in_window(local_dt.time(), item.start_time, item.end_time) for item in today_periods):
            return True

        # Un tramo 19:00-02:00 pertenece al día en que empieza. Para horas de
        # madrugada comprobamos también el tramo nocturno del día anterior.
        previous_weekday = (local_dt.weekday() - 1) % 7
        return any(
            item.start_time > item.end_time and local_dt.time() < item.end_time
            for item in periods
            if item.weekday == previous_weekday
        )

    @staticmethod
    def _period_label(period: str, start: datetime, end: datetime) -> str:
        if period == "hoy":
            return start.strftime("%d/%m/%Y")
        if period == "semana":
            return f"{start.strftime('%d/%m')} – {(end - timedelta(days=1)).strftime('%d/%m/%Y')}"
        return f"{MONTH_NAMES[start.month].capitalize()} {start.year}"

    @staticmethod
    def _insights(activity: dict, service: dict, calls: dict) -> list[str]:
        insights: list[str] = []
        if service["dia_punta"]:
            day = service["dia_punta"]
            insights.append(f"El día con más carga concentra {day['personas']} comensales en {day['reservas']} reservas.")
        if activity["reservas_recibidas"]:
            share = round(activity["reservas_alchify"] / activity["reservas_recibidas"] * 100)
            insights.append(f"Alchify ha gestionado automáticamente el {share}% de las nuevas reservas del periodo.")
        if calls["fuera_de_horario"]:
            insights.append(f"Alchify atendió {calls['fuera_de_horario']} llamadas fuera del horario de apertura.")
        if not insights:
            insights.append("Aún no hay suficiente actividad en este periodo para destacar una tendencia.")
        return insights[:3]
