from alchify_realtime_test.models import SessionResult, TranscriptTurn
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
