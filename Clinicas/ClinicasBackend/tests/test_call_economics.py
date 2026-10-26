from decimal import Decimal

from google.genai import types

from alchify_clinics.economics.service import (
    CallEconomicsRecorder,
    RuntimeCallTracker,
    normalize_usage_message,
)


def _usage_message(**kwargs):
    return type("Message", (), {"usage_metadata": types.UsageMetadata(**kwargs)})()


def test_normalize_usage_metadata_preserves_modalities_and_optional_counters():
    message = _usage_message(
        prompt_token_count=15,
        cached_content_token_count=2,
        response_token_count=9,
        tool_use_prompt_token_count=3,
        thoughts_token_count=1,
        total_token_count=24,
        prompt_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.TEXT, token_count=5),
            types.ModalityTokenCount(
                modality=types.MediaModality.AUDIO, token_count=10
            ),
        ],
        response_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.TEXT, token_count=4),
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=5),
        ],
    )

    result = normalize_usage_message(message)

    assert result["input_text_tokens"] == 5
    assert result["input_audio_tokens"] == 10
    assert result["output_text_tokens"] == 4
    assert result["output_audio_tokens"] == 5
    assert result["cached_tokens"] == 2
    assert result["tool_use_prompt_tokens"] == 3
    assert result["thoughts_tokens"] == 1
    assert result["total_tokens"] == 24
    assert result["raw_usage"]["prompt_token_count"] == 15


def test_recorder_sums_turns_and_reconnections_without_blocking_io():
    recorder = CallEconomicsRecorder(
        call_id=7,
        clinic_id="alchi-burger",
        model="gemini-live-2.5-flash-native-audio",
        region="europe-southwest1",
    )
    message = _usage_message(
        prompt_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=10)
        ],
        response_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=20)
        ],
        total_token_count=30,
    )
    recorder.start_session(0, "connection-a")
    recorder.start_session(1, "connection-b")
    assert recorder.record_usage_message(message, session_index=0)
    assert recorder.record_usage_message(message, session_index=1)
    exported = recorder.export()
    assert recorder.event_count == 2
    assert [row["session_index"] for row in exported["sessions"]] == [0, 1]
    assert (
        sum(
            event["output_audio_tokens"]
            for session in exported["sessions"]
            for event in session["events"]
        )
        == 40
    )


def test_recorder_deduplicates_and_deltas_cumulative_live_usage():
    recorder = CallEconomicsRecorder(
        call_id=8,
        clinic_id="alchi-burger",
        model="m",
        region="r",
    )
    recorder.start_session(0, "connection-a")
    first = _usage_message(
        prompt_token_count=10,
        response_token_count=5,
        total_token_count=15,
    )
    second = _usage_message(
        prompt_token_count=20,
        response_token_count=9,
        total_token_count=29,
    )
    assert recorder.record_usage_message(first, session_index=0)
    assert not recorder.record_usage_message(first, session_index=0)
    assert recorder.record_usage_message(second, session_index=0)
    events = recorder.export()["sessions"][0]["events"]
    assert len(events) == 2
    assert events[1]["total_tokens"] == 14


def test_recorder_keeps_prewarm_usage_until_a_real_call_id_is_available():
    recorder = CallEconomicsRecorder(
        call_id=None,
        clinic_id="alchi-burger",
        model="m",
        region="r",
    )
    recorder.start_session(0, "prewarm-connection")
    message = _usage_message(
        prompt_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=10)
        ],
        response_tokens_details=[
            types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=20)
        ],
        total_token_count=30,
    )

    assert recorder.record_usage_message(message, session_index=0)
    recorder.bind_call(42)

    assert recorder.call_id == 42
    assert recorder.event_count == 1
    assert recorder.pricing_complete is True


def test_recorder_does_not_claim_pricing_complete_without_modality_details():
    recorder = CallEconomicsRecorder(
        call_id=9,
        clinic_id="alchi-burger",
        model="m",
        region="r",
    )
    recorder.start_session(0, "connection-a")

    assert recorder.record_usage_message(
        _usage_message(total_token_count=12), session_index=0
    )

    assert recorder.pricing_complete is False


def test_runtime_tracker_splits_overlapping_calls():
    tracker = RuntimeCallTracker()
    tracker._last_tick -= 2
    tracker.register(1, cpu=Decimal("1"), memory=Decimal("0.5"))
    tracker._last_tick -= 2
    tracker.register(2, cpu=Decimal("1"), memory=Decimal("1"))
    tracker._last_tick -= 2
    first = tracker.unregister(1)
    second = tracker.unregister(2)
    assert first["seconds"] > 0
    assert second["seconds"] > 0
    assert first["peak_concurrency"] == 2
    assert second["peak_concurrency"] == 2
