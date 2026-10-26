"""Reglas horarias estructuradas del clinica activo."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from alchify_clinics.clinic.runtime import get_clinic_config


WEEKDAY_NAMES = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)


def _contains(value: time, start: time, end: time) -> bool:
    # Un fin 00:00 o menor/igual al inicio representa un tramo que cruza medianoche.
    return start <= value if end <= start else start <= value <= end


def periods_for(service_date: date, period_type: str) -> tuple[tuple[time, time], ...]:
    config = get_clinic_config()
    exceptions = [
        item
        for item in config.schedule_exceptions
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


def is_service_open(
    service_date: date, value: time, period_type: str = "appointments"
) -> bool:
    def contains(start, end):
        if period_type == "opening":
            return start <= value if end <= start else start <= value < end
        return _contains(value, start, end)

    if any(
        contains(start, end) for start, end in periods_for(service_date, period_type)
    ):
        return True
    previous = periods_for(service_date - timedelta(days=1), period_type)
    return any(
        end <= start and (value < end if period_type == "opening" else value <= end)
        for start, end in previous
    )


def opening_status_context(now: datetime | None = None) -> str:
    """Backend fact for the call; no clock tool or spoken time is needed."""
    config = get_clinic_config()
    local = (now or datetime.now(ZoneInfo(config.timezone))).astimezone(
        ZoneInfo(config.timezone)
    )
    known = any(
        p.period_type == "opening"
        for p in config.schedule_periods + config.schedule_exceptions
    )
    state = (
        (
            "abierto"
            if is_service_open(local.date(), local.time(), "opening")
            else "cerrado"
        )
        if known
        else "desconocido"
    )
    return (
        f"Estado actual del clinica: {state}. "
        "Para preguntas sobre si está abierto ahora, usa este estado calculado por el sistema; "
        "no lo deduzcas de los horarios ni consultes la herramienta de hora. "
        "Si es desconocido, indica que no puedes confirmar la apertura. "
        "Es contexto interno: no anuncies la hora ni lo menciones salvo que el cliente pregunte por la apertura."
    )


def is_open_day(service_date: date, period_type: str = "appointments") -> bool:
    return bool(periods_for(service_date, period_type))


def closed_days_text() -> str:
    config = get_clinic_config()
    open_weekdays = {
        p.weekday for p in config.schedule_periods if p.period_type == "appointments"
    }
    days = [WEEKDAY_NAMES[index] for index in range(7) if index not in open_weekdays]
    if len(days) < 2:
        return "".join(days)
    return f"{', '.join(days[:-1])} y {days[-1]}"


def schedule_context() -> str:
    config = get_clinic_config()
    lines = []
    for weekday in range(7):
        for period_type in ("opening", "appointments"):
            periods = [
                p
                for p in config.schedule_periods
                if p.weekday == weekday and p.period_type == period_type
            ]
            if periods:
                rendered = ", ".join(
                    f"{p.start_time:%H:%M}-{p.end_time:%H:%M}" for p in periods
                )
                lines.append(f"{WEEKDAY_NAMES[weekday]} {period_type}: {rendered}")
    return "\n".join(lines)
