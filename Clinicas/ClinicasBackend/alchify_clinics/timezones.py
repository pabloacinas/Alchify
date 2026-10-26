"""Explicit conversion between clinic wall clocks and UTC instants."""

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("El instante debe incluir una zona horaria.")
    return value.astimezone(timezone.utc)


def local_start(day: date, hour: time, zone: ZoneInfo) -> datetime:
    """Reject missing/repeated wall times because HH:MM has no fold selector."""
    wall = datetime.combine(day, hour).replace(tzinfo=None)
    first = wall.replace(tzinfo=zone, fold=0)
    second = wall.replace(tzinfo=zone, fold=1)
    valid = [
        candidate
        for candidate in (first, second)
        if as_utc(candidate).astimezone(zone).replace(tzinfo=None) == wall
    ]
    if not valid:
        raise ValueError("La hora no existe por el cambio de horario del clinica.")
    if len({as_utc(candidate) for candidate in valid}) > 1:
        raise ValueError("La hora se repite por el cambio de horario; elige otra hora.")
    return as_utc(valid[0])
