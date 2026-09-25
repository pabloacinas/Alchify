from dataclasses import replace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from alchify.restaurant.runtime import (
    RestaurantRuntimeError, ScheduleException, SchedulePeriod,
    _greeting_path_for_voice, _greeting_period, _load_greeting_wavs,
    _validate_prompt, _validate_wav, configure_restaurant,
    get_restaurant_config,
)
from alchify.database.models import RestaurantResource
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


def test_saludo_dinamico_no_exige_recurso_wav(monkeypatch):
    monkeypatch.setattr("alchify.config.Config.SALUDO_GRABACION", True)

    assert _load_greeting_wavs([], lambda _path: (_ for _ in ()).throw(AssertionError)) == {}


def test_saludo_pregrabado_sigue_exigiendo_recurso_wav(monkeypatch):
    monkeypatch.setattr("alchify.config.Config.SALUDO_GRABACION", False)

    with pytest.raises(RestaurantRuntimeError, match="exactamente un saludo WAV"):
        _load_greeting_wavs([], lambda _path: b"")


def test_saludo_pregrabado_carga_las_tres_franjas(monkeypatch):
    monkeypatch.setattr("alchify.config.Config.SALUDO_GRABACION", False)
    resource = RestaurantResource(
        restaurant_id="test-restaurant",
        resource_type="greeting_audio",
        object_path="audio/greeting.wav",
        required=True,
        enabled=True,
    )
    wav = get_restaurant_config().greeting_wavs["buenos_dias"]

    loaded = _load_greeting_wavs([resource], lambda _path: wav)

    assert set(loaded) == {"buenos_dias", "buenas_tardes", "buenas_noches"}
