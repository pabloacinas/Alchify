"""Pruebas del flujo TwiML de transferencia sin tocar la base de datos real."""
from unittest.mock import patch

from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from alchify.config import Config
from alchify.telephony.server import app


def test_voice_incluye_redirect_a_post_stream():
    client = TestClient(app)

    response = client.post("/voice", data={"From": "+34600111222"})

    assert response.status_code == 200
    assert "<Connect><Stream" in response.text
    assert "<Redirect method=\"POST\">" in response.text
    assert "/voice/post-stream" in response.text


def test_twiml_transmite_call_sid_al_media_stream():
    client = TestClient(app)
    response = client.post("/voice", data={"From": "+34600111222", "CallSid": "CA123"})
    assert 'name="callSid" value="CA123"' in response.text


def test_post_stream_transfiere_si_el_estado_lo_indica(monkeypatch):
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", True)
    client = TestClient(app)
    estado = {"estado": "transferida", "transferida_a": "+34600111222"}

    with patch(
        "alchify.telephony.server.HISTORIAL_LLAMADAS.obtener_estado_por_call_sid",
        return_value=estado,
    ):
        response = client.post("/voice/post-stream", data={"CallSid": "CA123"})

    assert response.status_code == 200
    assert "<Dial" in response.text
    assert "<Number>+34600111222</Number>" in response.text
    assert "/voice/transfer-status" in response.text


def test_post_stream_no_transfiere_si_la_opcion_esta_deshabilitada(monkeypatch):
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", False)
    client = TestClient(app)
    estado = {"estado": "transferida", "transferida_a": "+34600111222"}

    with patch(
        "alchify.telephony.server.HISTORIAL_LLAMADAS.obtener_estado_por_call_sid",
        return_value=estado,
    ):
        response = client.post("/voice/post-stream", data={"CallSid": "CA123"})

    assert "<Hangup/>" in response.text
    assert "<Dial" not in response.text


def test_post_stream_cuelga_si_no_hay_transferencia_pendiente():
    client = TestClient(app)

    with patch(
        "alchify.telephony.server.HISTORIAL_LLAMADAS.obtener_estado_por_call_sid",
        return_value={"estado": "completada", "transferida_a": None},
    ):
        response = client.post("/voice/post-stream", data={"CallSid": "CA123"})

    assert response.status_code == 200
    assert "<Hangup/>" in response.text
    assert "<Dial" not in response.text


def test_transfer_status_cuelga_cuando_la_llamada_se_completo():
    client = TestClient(app)

    response = client.post(
        "/voice/transfer-status",
        data={"DialCallStatus": "completed", "From": "+34600111222"},
    )

    assert response.status_code == 200
    assert response.text == '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>'


def test_transfer_status_se_disculpa_si_nadie_contesta():
    client = TestClient(app)

    response = client.post(
        "/voice/transfer-status",
        data={"DialCallStatus": "no-answer", "From": "+34600111222"},
    )

    assert response.status_code == 200
    assert "<Say" in response.text
    assert "<Hangup/>" in response.text


def test_voice_rechaza_webhook_sin_firma_cuando_validacion_esta_activa(monkeypatch):
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", True)
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "test-token")
    client = TestClient(app)

    response = client.post("/voice", data={"From": "+34600111222"})

    assert response.status_code == 403


def test_voice_acepta_firma_twilio_valida(monkeypatch):
    monkeypatch.setattr(Config, "TWILIO_VALIDATE_SIGNATURES", True)
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "test-token")
    params = {"From": "+34600111222"}
    signature = RequestValidator("test-token").compute_signature(
        "http://testserver/voice",
        params,
    )
    client = TestClient(app)

    response = client.post(
        "/voice",
        data=params,
        headers={"X-Twilio-Signature": signature},
    )

    assert response.status_code == 200
