"""Reglas horarias estructuradas del restaurante activo."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from alchify.restaurant.runtime import get_restaurant_config


WEEKDAY_NAMES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _contains(value: time, start: time, end: time) -> bool:
    # Un fin 00:00 o menor/igual al inicio representa un tramo que cruza medianoche.
    return start <= value if end <= start else start <= value <= end


def periods_for(service_date: date, period_type: str) -> tuple[tuple[time, time], ...]:
    config = get_restaurant_config()
    exceptions = [
        item for item in config.schedule_exceptions
        if item.service_date == service_date and item.period_type == period_type
    ]
    if exceptions:
        if any(item.closed for item in exceptions):
            return ()
        return tuple(
            (item.start_time, item.end_time)
            for item in exceptions
            if item.start_time is not None and item.end_time is not None
        )
    return tuple(
        (item.start_time, item.end_time)
        for item in config.schedule_periods
        if item.weekday == service_date.weekday() and item.period_type == period_type
    )


def is_service_open(service_date: date, value: time, period_type: str = "kitchen") -> bool:
    if any(_contains(value, start, end) for start, end in periods_for(service_date, period_type)):
        return True
    previous = periods_for(service_date - timedelta(days=1), period_type)
    return any(end <= start and value <= end for start, end in previous)


def is_open_day(service_date: date, period_type: str = "kitchen") -> bool:
    return bool(periods_for(service_date, period_type))


def closed_days_text() -> str:
    config = get_restaurant_config()
    open_weekdays = {p.weekday for p in config.schedule_periods if p.period_type == "kitchen"}
    days = [WEEKDAY_NAMES[index] for index in range(7) if index not in open_weekdays]
    if len(days) < 2:
        return "".join(days)
    return f"{', '.join(days[:-1])} y {days[-1]}"


def schedule_context() -> str:
    config = get_restaurant_config()
    lines = []
    for weekday in range(7):
        for period_type in ("opening", "kitchen"):
            periods = [p for p in config.schedule_periods if p.weekday == weekday and p.period_type == period_type]
            if periods:
                rendered = ", ".join(f"{p.start_time:%H:%M}-{p.end_time:%H:%M}" for p in periods)
                lines.append(f"{WEEKDAY_NAMES[weekday]} {period_type}: {rendered}")
    return "\n".join(lines)
