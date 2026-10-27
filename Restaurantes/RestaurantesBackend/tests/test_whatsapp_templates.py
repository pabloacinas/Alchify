import json
from unittest.mock import patch

import pytest

from alchify.messaging.whatsapp import (
    _construir_comprobante_reserva,
    _normalizar_telefono,
    enviar_cancelacion_async,
    enviar_comprobante_reserva_async,
    _enviar as enviar_real,
    AYUDA_RESERVA,
)
from alchify.config import Config
from alchify.messaging.template_contracts import RESERVATION_TEMPLATE, TEMPLATE_FIELDS


def test_comprobante_indica_el_comando_de_cancelacion_con_su_codigo():
    mensaje = _construir_comprobante_reserva("Alfredo", "2026-08-22", "22:00", 2, "010591", "Comedor")

    assert "Tu código de reserva es: 010591." in mensaje
    assert "responde CANCELAR 010591 a este mensaje." in mensaje


def test_normalizar_telefono_acepta_el_prefijo_de_twilio_whatsapp():
    assert _normalizar_telefono("whatsapp:+34600111222") == "+34600111222"


@patch("alchify.messaging.whatsapp._enviar")
@patch("alchify.messaging.whatsapp.Config")
def test_comprobante_usa_variables_del_template_multirestaurante(config, enviar):
    config.WHATSAPP_ENABLED = True
    config.WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    config.TWILIO_WHATSAPP_FROM_NUMBER = "+34600111222"
    config.WHATSAPP_CHATBOT_ENABLED = False
    config.TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT = "HXcomprobanteaprobado"

    enviar_comprobante_reserva_async(
        "Jose Ramón", "22/08/2026", "22:00", 2, "600111222", "010591", "Comedor"
    )

    enviar.assert_called_once()
    assert enviar.call_args.args[:3] == ("+34600111222", None, "HXcomprobanteaprobado")
    assert json.loads(enviar.call_args.args[3]) == {
        "1": "Jose Ramon", "2": "Alchi Burger", "3": "22/08/2026", "4": "22:00",
        "5": "2", "6": "010591", "7": "Comedor", "8": AYUDA_RESERVA,
    }


@patch("alchify.messaging.whatsapp._enviar")
@patch("alchify.messaging.whatsapp.Config")
def test_comprobante_usa_sid_del_chatbot(config, enviar):
    config.WHATSAPP_ENABLED = True
    config.WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    config.TWILIO_WHATSAPP_FROM_NUMBER = "+34600111222"
    config.WHATSAPP_CHATBOT_ENABLED = True
    config.TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT = "HXchatbot"

    enviar_comprobante_reserva_async(
        "Cliente", "22/08/2026", "22:00", 2, "600111222", "010591", "Comedor"
    )

    assert enviar.call_args.args[2] == "HXchatbot"


@patch("alchify.messaging.whatsapp._enviar")
@patch("alchify.messaging.whatsapp.Config")
def test_comprobante_sin_sid_usa_texto_directo(config, enviar):
    config.WHATSAPP_ENABLED = True
    config.WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    config.TWILIO_WHATSAPP_FROM_NUMBER = "+34600111222"
    config.WHATSAPP_CHATBOT_ENABLED = True
    config.TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT = ""

    enviar_comprobante_reserva_async(
        "Cliente", "22/08/2026", "22:00", 2, "600111222", "010591", "Comedor"
    )

    assert len(enviar.call_args.args) == 2
    assert "010591" in enviar.call_args.args[1]


@patch("alchify.messaging.whatsapp._enviar")
@patch("alchify.messaging.whatsapp.Config")
def test_cancelacion_usa_plantilla_aprobada_fuera_del_sandbox(config, enviar):
    config.WHATSAPP_ENABLED = True
    config.WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    config.TWILIO_WHATSAPP_FROM_NUMBER = "+34600111222"
    config.TWILIO_WHATSAPP_CONTENT_SID_CANCELACION = "HXcancelacionaprobada"

    enviar_cancelacion_async("600111222", "Jose Ramón")

    enviar.assert_called_once_with(
        "+34600111222",
        None,
        "HXcancelacionaprobada",
        '{"1": "Jose Ramon", "2": "Alchi Burger"}',
    )


@patch("alchify.messaging.whatsapp._enviar")
@patch("alchify.messaging.whatsapp.Config")
def test_cancelacion_mantiene_texto_directo_en_sandbox(config, enviar):
    config.WHATSAPP_ENABLED = True
    config.WHATSAPP_DEFAULT_COUNTRY_CODE = "+34"
    config.TWILIO_WHATSAPP_FROM_NUMBER = "whatsapp:+14155238886"
    config.TWILIO_WHATSAPP_CONTENT_SID_CANCELACION = "HXcancelacionaprobada"

    enviar_cancelacion_async("600111222", "Jose Ramón")

    destino, mensaje = enviar.call_args.args
    assert destino == "+34600111222"
    assert mensaje == (
        "Hola Jose Ramon. Te confirmamos que tu reserva en Alchi Burger ha sido cancelada. "
        "Si deseas realizar una nueva reserva, llámanos. Gracias."
    )


def test_comprobante_no_reutiliza_ejemplos_ni_observaciones_anteriores(monkeypatch):
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)
    monkeypatch.setattr(Config, "TWILIO_WHATSAPP_FROM_NUMBER", "+34600111222")
    monkeypatch.setattr(Config, RESERVATION_TEMPLATE, "HXreserva")
    with patch("alchify.messaging.whatsapp._enviar") as enviar:
        for observaciones, esperado in [
            ("1 silla de ruedas", "Hemos apuntado: 1 silla de ruedas"),
            (None, AYUDA_RESERVA),
            ("Alergia\na los frutos\tsecos", "Hemos apuntado: Alergia a los frutos secos"),
            (" \n\t ", AYUDA_RESERVA),
        ]:
            enviar_comprobante_reserva_async("Jaime", "28/10/2026", "21:00", 3, "600111222", "369011", "Comedor", observaciones=observaciones)
            variables = json.loads(enviar.call_args.args[3])
            assert variables["8"].startswith(esperado)
            assert "carrito" not in variables["8"]
            assert "\n" not in variables["8"] and "\t" not in variables["8"]
            if esperado == AYUDA_RESERVA:
                assert variables["8"] == AYUDA_RESERVA


def test_texto_directo_incluye_observaciones_sin_ia(monkeypatch):
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", False)
    text = _construir_comprobante_reserva("Jaime", "28/10/2026", "21:00", 3, "369011", "Comedor", "1 silla de ruedas")
    assert "Hemos apuntado: 1 silla de ruedas" in text
    assert "carrito" not in text


@pytest.mark.parametrize("setting", TEMPLATE_FIELDS)
def test_transporte_rechaza_variables_omitidas_o_vacias_antes_de_contactar_twilio(monkeypatch, setting):
    for name in TEMPLATE_FIELDS:
        monkeypatch.setattr(Config, name, "")
    monkeypatch.setattr(Config, setting, "HXtest")
    size = len(TEMPLATE_FIELDS[setting])
    valid = {str(i): "valor" for i in range(1, size + 1)}
    for invalid in [
        {k: v for k, v in valid.items() if k != str(size)},
        {**valid, "1": None}, {**valid, "1": " \n\t"}, {**valid, "99": "extra"},
        {**valid, "1": "a" * 1601}, [],
    ]:
        with patch("twilio.rest.Client") as client:
            result = enviar_real("+34600111222", content_sid="HXtest", content_variables=json.dumps(invalid))
            assert result == {"ok": False, "error": "variables_plantilla_invalidas", "permanent": True}
            client.assert_not_called()


def test_transporte_normaliza_variables_y_no_envia_defaults(monkeypatch):
    for name in TEMPLATE_FIELDS:
        monkeypatch.setattr(Config, name, "")
    monkeypatch.setattr(Config, RESERVATION_TEMPLATE, "HXtest")
    monkeypatch.setattr(Config, "TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "test")
    monkeypatch.setattr(Config, "TWILIO_WHATSAPP_FROM_NUMBER", "+34600111222")
    variables = {str(i): "valor" for i in range(1, 9)}
    variables["8"] = "Hemos apuntado: 1 silla\nde ruedas.\t Ayuda"
    with patch("twilio.rest.Client") as client, patch("alchify.messaging.whatsapp.BillingUsageService"):
        client.return_value.messages.create.return_value.sid = "MMtest"
        assert enviar_real("+34600111222", content_sid="HXtest", content_variables=json.dumps(variables))["ok"]
        sent = json.loads(client.return_value.messages.create.call_args.kwargs["content_variables"])
        assert sent["8"] == "Hemos apuntado: 1 silla de ruedas. Ayuda"
