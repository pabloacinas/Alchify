import json
from types import SimpleNamespace

from google.genai.errors import APIError

from alchify_clinics.telephony.diagnostics import (
    emit_diagnostic,
    error_details,
    safe_text,
)
from alchify_clinics.telephony.live import ControladorTelefoniaLive


def test_google_error_preserves_quota_evidence_and_request_id_without_credentials():
    error = APIError(
        429,
        {
            "error": {
                "code": 429,
                "status": "RESOURCE_EXHAUSTED",
                "message": "Resource exhausted",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaMetric": "aiplatform.googleapis.com/bidi_streaming",
                                "quotaId": "ConcurrentRequests",
                                "quotaDimensions": {
                                    "region": "europe-southwest1",
                                    "model": "live",
                                },
                                "quotaValue": 5,
                            }
                        ],
                    }
                ],
                "api_key": "credential-must-not-appear",
                "request": {"contents": "private dialogue"},
            }
        },
        response=SimpleNamespace(
            headers={
                "x-request-id": "request-123",
                "retry-after": "5",
                "authorization": "secret",
            }
        ),
    )
    result = error_details(error)
    encoded = json.dumps(result)
    assert result["code"] == 429
    assert result["status"] == "RESOURCE_EXHAUSTED"
    assert result["response_headers"] == {
        "x-request-id": "request-123",
        "retry-after": "5",
    }
    assert "ConcurrentRequests" in encoded
    assert "europe-southwest1" in encoded
    assert "credential-must-not-appear" not in encoded
    assert "private dialogue" not in encoded
    assert "authorization" not in encoded


def test_resource_exhausted_alone_does_not_invent_quota_exhaustion():
    result = error_details(
        RuntimeError("1011 Resource exhausted. Please try again later.")
    )
    assert result["message"] == "1011 Resource exhausted. Please try again later."
    assert "google_rpc" not in result
    assert "quota_exhausted" not in result


def test_error_redaction_keeps_operational_reason():
    result = safe_text(
        '1011 Input data processing failed; +34600111222 person@example.com bearer token123 "api_key": "secret123" handle=private-resumption'
    )
    assert "Input data processing failed" in result
    for private in (
        "+34600111222",
        "person@example.com",
        "token123",
        "secret123",
        "private-resumption",
    ):
        assert private not in result


def test_cloud_event_has_severity_and_revision(capsys, monkeypatch):
    monkeypatch.setenv("K_REVISION", "test-revision")
    event = json.loads(
        emit_diagnostic("live_failed", severity="ERROR", call_sid="CA123")
    )
    assert json.loads(capsys.readouterr().out) == event
    assert event["revision"] == "test-revision"
    assert event["severity"] == "ERROR"
    assert event["call_sid"] == "CA123"


def test_prewarm_failure_is_kept_in_the_call_history_after_stream_attaches():
    controller = object.__new__(ControladorTelefoniaLive)
    controller._diagnostic_events = [
        json.dumps(
            {
                "event": "live_session_failed",
                "call_sid": "CA123",
                "call_id": None,
                "timestamp": "original-time",
                "error": {"message": "Resource exhausted"},
            }
        )
    ]
    persisted = []
    controller.conservar_diagnostico_prewarm(persisted.append, 297)
    event = json.loads(persisted[0].removeprefix("[LIVE][DIAG] "))
    assert event["call_id"] == 297
    assert event["timestamp"] == "original-time"
    assert event["prewarm"] is True
    assert event["error"]["message"] == "Resource exhausted"
    assert controller._diagnostic_events == []
