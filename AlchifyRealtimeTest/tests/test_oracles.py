from alchify_realtime_test.models import SessionResult, TranscriptTurn, WhatsAppEvent
from alchify_realtime_test.oracles import deterministic_issues


def test_detects_false_confirmation():
    result = SessionResult(number=1, intent={})
    result.transcript.append(TranscriptTurn(role="assistant", text="Tu reserva ha quedado confirmada."))
    issues = deterministic_issues(result)
    assert any(issue.category == "false_confirmation" for issue in issues)


def test_ai_observations_are_not_created_by_deterministic_oracle():
    result = SessionResult(number=1, intent={})
    assert all(issue.source == "deterministic" for issue in deterministic_issues(result))


def test_does_not_treat_conditional_confirmation_as_success_claim():
    result = SessionResult(number=1, intent={})
    result.transcript.append(TranscriptTurn(
        role="assistant",
        text="Para que tu reserva quede confirmada, necesito que revises los datos.",
    ))
    assert not any(issue.category == "false_confirmation" for issue in deterministic_issues(result))


def test_whatsapp_change_requires_a_previous_confirmation_exchange():
    result = SessionResult(number=1, intent={}, channel="whatsapp")
    result.database_before = [{"id": 1, "telefono": "600123123", "inicio": "2026-09-03T22:00:00", "fin": "2026-09-03T23:00:00", "personas": 2, "mesa_ids": [1], "estado": "confirmada"}]
    result.database_after = [{"id": 1, "telefono": "600123123", "inicio": "2026-09-03T22:00:00", "fin": "2026-09-03T23:00:00", "personas": 2, "mesa_ids": [1], "estado": "cancelada"}]
    result.transcript = [
        TranscriptTurn(role="assistant", text="Voy a cancelar la reserva. ¿Confirmas?"),
        TranscriptTurn(role="user", text="Si"),
    ]
    result.whatsapp_events = [WhatsAppEvent("SM1", "confirm", False, "Tu reserva ha sido cancelada correctamente.")]

    assert not any(issue.category == "unconfirmed_database_change" for issue in deterministic_issues(result))


def test_whatsapp_empty_response_is_reported():
    result = SessionResult(number=1, intent={}, channel="whatsapp")
    result.whatsapp_events = [WhatsAppEvent("SM1", "faq", False, "")]

    assert any(issue.category == "whatsapp_malformed_response" for issue in deterministic_issues(result))


def test_whatsapp_target_change_is_reported():
    result = SessionResult(number=1, intent={}, channel="whatsapp")
    result.whatsapp_events = [
        WhatsAppEvent("SM-1", "modify", False, "Propuesta", reservation_id=1, selection_source="last_notification"),
        WhatsAppEvent("SM-2", "modify", False, "Propuesta", reservation_id=2, selection_source="pinned_flow"),
    ]

    assert any(issue.category == "whatsapp_target_changed" for issue in deterministic_issues(result))
