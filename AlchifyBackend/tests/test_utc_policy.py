from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from alchify.database.repository import PostgresRepository
from alchify.timezones import as_utc, local_start


@pytest.mark.parametrize("zone", ["Europe/Madrid", "Atlantic/Canary", "America/New_York", "Pacific/Kiritimati"])
def test_local_reservation_roundtrip_preserves_wall_time(zone):
    tz = ZoneInfo(zone)
    start = local_start(date(2026, 10, 4), time(20, 30), tz)
    assert start.tzinfo == timezone.utc
    assert start.astimezone(tz).replace(tzinfo=None) == datetime(2026, 10, 4, 20, 30)


@pytest.mark.parametrize("day", [date(2027, 3, 28), date(2026, 10, 25)])
def test_hhmm_contract_rejects_nonexistent_and_repeated_hours(day):
    with pytest.raises(ValueError, match="cambio de horario"):
        local_start(day, time(2, 30), ZoneInfo("Europe/Madrid"))


def test_utc_instants_require_an_offset():
    with pytest.raises(ValueError, match="zona horaria"):
        as_utc(datetime(2026, 10, 4, 14))


@pytest.mark.parametrize("start", ["2027-03-28T01:30:00+01:00", "2026-10-25T02:30:00+02:00"])
def test_duration_is_elapsed_time_even_when_local_offset_changes(start):
    repo = PostgresRepository.__new__(PostgresRepository)
    repo._timezone = ZoneInfo("Europe/Madrid")
    instant = datetime.fromisoformat(start).astimezone(repo._timezone)
    end = repo._a_hora_fin(instant)
    assert end.tzinfo == timezone.utc
    assert end - as_utc(instant) == timedelta(minutes=60)


def test_repository_metadata_and_starts_are_utc():
    repo = PostgresRepository.__new__(PostgresRepository)
    repo._timezone = ZoneInfo("Europe/Madrid")
    start = datetime(2026, 10, 4, 20, 30, tzinfo=repo._timezone)
    record = SimpleNamespace(
        id=1, ubicacion_id="1", inicio=start, fin=start + timedelta(hours=1),
        personas=2, nombre="Test", telefono="test", estado="confirmada", tipo="reserva",
        modo_asignacion="automatica", modo_servicio="complete", confirmacion_manual=False, origen="aplicacion",
        observaciones=None, decidida_en=start, decidida_por_usuario_id=None,
        motivo_decision=None, finalizada_en=None, codigo_confirmacion="123456",
        creado_en=start, actualizado_en=start,
    )
    result = repo._reserva_to_dict(record)
    assert result["hora_local"] == "20:30"
    for field in ("inicio", "fin", "creado_en", "actualizado_en", "decidida_en"):
        assert result[field].tzinfo == timezone.utc


def test_version_cannot_drop_an_offset_to_match_a_naive_value():
    assert not PostgresRepository._version_coincide("2026-10-04T14:00:00Z", "2026-10-04T14:00:00")
    assert PostgresRepository._version_coincide("2026-10-04T14:00:00Z", "2026-10-04T16:00:00+02:00")
