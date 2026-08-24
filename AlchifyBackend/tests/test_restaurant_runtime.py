from dataclasses import replace
from datetime import date, time

import pytest

from alchify.restaurant.runtime import (
    RestaurantRuntimeError, ScheduleException, SchedulePeriod,
    _validate_prompt, _validate_wav, configure_restaurant,
    get_restaurant_config,
)
from alchify.restaurant.schedule import is_service_open


def test_horario_estructurado_admite_medianoche_y_excepciones():
    base = get_restaurant_config()
    configure_restaurant(replace(
        base,
        schedule_periods=(SchedulePeriod(0, "kitchen", time(20), time(2)),),
        schedule_exceptions=(ScheduleException(date(2026, 8, 25), "kitchen", True, None, None),),
    ))
    assert is_service_open(date(2026, 8, 24), time(23, 30))
    assert is_service_open(date(2026, 8, 25), time(1, 30))
    assert not is_service_open(date(2026, 8, 25), time(21))


def test_prompt_y_wav_invalidos_fallan_antes_de_servir_trafico():
    with pytest.raises(RestaurantRuntimeError, match="desconocidos"):
        _validate_prompt("Hola {campo_no_soportado}")
    with pytest.raises(RestaurantRuntimeError, match="WAV"):
        _validate_wav(b"no-es-audio")
