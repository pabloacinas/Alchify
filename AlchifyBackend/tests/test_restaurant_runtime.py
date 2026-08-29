from dataclasses import replace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from alchify.restaurant.runtime import (
    RestaurantRuntimeError, ScheduleException, SchedulePeriod,
    _greeting_path_for_voice, _greeting_period, _validate_prompt, _validate_wav, configure_restaurant,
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


def test_saludo_inicial_resuelve_voz_y_frase_horaria():
    assert _greeting_path_for_voice("audio/greeting.wav", "Kore", "buenos_dias") == "audio/buenos_dias/greeting_kore.wav"
    assert _greeting_path_for_voice("audio/greeting.wav", "  Umbriel  ", "buenas_tardes") == "audio/buenas_tardes/greeting_umbriel.wav"
    assert _greeting_path_for_voice("audio/otro.wav", "Kore", "buenos_dias") == "audio/otro.wav"
    assert _greeting_path_for_voice("audio/greeting.wav", "Kore/../../", "buenos_dias") == "audio/greeting.wav"
    madrid = ZoneInfo("Europe/Madrid")
    assert _greeting_period(datetime(2026, 8, 29, 12, 59, tzinfo=madrid)) == "buenos_dias"
    assert _greeting_period(datetime(2026, 8, 29, 13, 0, tzinfo=madrid)) == "buenas_tardes"
    assert _greeting_period(datetime(2026, 8, 29, 21, 0, tzinfo=madrid)) == "buenas_noches"
