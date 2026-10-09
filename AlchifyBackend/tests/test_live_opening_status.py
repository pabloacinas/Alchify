import asyncio
from dataclasses import replace
from datetime import date, datetime, time, timezone
from unittest.mock import AsyncMock

from alchify.restaurant.runtime import ScheduleException, SchedulePeriod, configure_restaurant, get_restaurant_config
from alchify.restaurant.schedule import is_service_open, opening_status_context
from alchify.voice.live.orchestrator import _hora_para_voz
from alchify.core.prompts import build_live_system_instruction
from alchify.voice.live.session import AUDIO_STREAM_END, GeminiLiveSession


def test_call_after_midnight_uses_computed_closed_state():
    context = opening_status_context(datetime(2026, 10, 4, 22, 28, tzinfo=timezone.utc))
    assert "Estado actual del restaurante: cerrado." in context
    instruction = build_live_system_instruction(carta_md="", horario_md="", restaurant=get_restaurant_config(), caller_phone=None, dynamic_greeting=True, opening_context=context)
    assert context in instruction
    assert _hora_para_voz("00:28") == "las doce y veintiocho de la madrugada"


def test_live_prompt_requires_explicit_location_and_reconfirmation_after_changes():
    instruction = build_live_system_instruction(
        carta_md="",
        horario_md="",
        restaurant=get_restaurant_config(),
        caller_phone="34600111222",
        dynamic_greeting=True,
    )

    assert "Haber preguntado no equivale a haber recibido el dato" in instruction
    assert "No consultes para adelantar la gestión ni para obtener alternativas mientras falten datos" in instruction
    assert "'¿Hay sitio?' no indican que sea una persona" in instruction
    assert "nunca autoriza a escoger Terraza ni ninguna otra por defecto" in instruction
    assert "¿Confirmas todos los datos de la reserva?" in instruction
    assert "no preguntes aparte si ese número es correcto" in instruction
    assert "no invoques la herramienta de confirmación en ese turno" in instruction
    assert "aunque la misma frase también contenga una afirmación" in instruction


def test_opening_close_is_exclusive_without_changing_kitchen_slots():
    configure_restaurant(replace(get_restaurant_config(), schedule_periods=(
        SchedulePeriod(6, "opening", time(19), time(0)),
        SchedulePeriod(6, "kitchen", time(19), time(23)),
    )))
    assert is_service_open(date(2026, 10, 4), time(23, 59), "opening")
    assert not is_service_open(date(2026, 10, 5), time(0), "opening")
    assert is_service_open(date(2026, 10, 4), time(23), "kitchen")


def test_overnight_opening_and_exception_are_respected():
    base = get_restaurant_config()
    configure_restaurant(replace(base, schedule_periods=(SchedulePeriod(6, "opening", time(19), time(2)),)))
    assert "restaurante: abierto." in opening_status_context(datetime(2026, 10, 4, 22, 28, tzinfo=timezone.utc))
    assert not is_service_open(date(2026, 10, 5), time(2), "opening")
    configure_restaurant(replace(base, schedule_exceptions=(ScheduleException(date(2026, 10, 4), "opening", True, None, None),)))
    assert "restaurante: cerrado." in opening_status_context(datetime(2026, 10, 4, 21, tzinfo=timezone.utc))


def test_missing_opening_schedule_is_not_guessed():
    configure_restaurant(replace(get_restaurant_config(), schedule_periods=(), schedule_exceptions=()))
    assert "restaurante: desconocido." in opening_status_context()


def test_context_refreshes_only_when_state_changes_before_turn_end():
    states = iter(["abierto", "cerrado", "cerrado"])
    adapter = GeminiLiveSession(None, "model", None, input_context=lambda: next(states), initial_input_context="abierto")
    session = AsyncMock()

    async def audio():
        for _ in range(3):
            yield AUDIO_STREAM_END

    asyncio.run(adapter.enviar_audio(session, audio(), 16000))
    calls = session.send_realtime_input.await_args_list
    assert len(calls) == 4
    assert calls[1].kwargs["text"].endswith("cerrado")
    assert "activity_end" in calls[2].kwargs
