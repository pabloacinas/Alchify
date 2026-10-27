from unittest.mock import patch

from alchify.config import Config
from alchify.messaging import service


RESERVATION_ARGS = (
    "Cliente",
    "30/08/2026",
    "21:00",
    2,
    "600111222",
    "123456",
    "Comedor",
)


def test_fallback_sms_a_whatsapp_conserva_observaciones(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)
    with (
        patch.object(service.sms, "enviar_comprobante_reserva_async", return_value={"ok": False}) as sms,
        patch.object(service.whatsapp, "enviar_comprobante_reserva_async", return_value={"ok": True}) as whatsapp,
    ):
        assert service.enviar_comprobante_reserva_async(*RESERVATION_ARGS, observaciones="1 silla de ruedas")["ok"]
    sms.assert_called_once_with(*RESERVATION_ARGS, observaciones="1 silla de ruedas")
    whatsapp.assert_called_once_with(*RESERVATION_ARGS, observaciones="1 silla de ruedas")


def test_sms_falla_y_hace_fallback_a_whatsapp(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)

    with (
        patch.object(service.sms, "enviar_comprobante_reserva_async", return_value={"ok": False, "error": "TwilioError"}) as send_sms,
        patch.object(service.whatsapp, "enviar_comprobante_reserva_async", return_value={"ok": True, "provider_sid": "WA1"}) as send_whatsapp,
    ):
        result = service.enviar_comprobante_reserva_async(*RESERVATION_ARGS)

    send_sms.assert_called_once_with(*RESERVATION_ARGS)
    send_whatsapp.assert_called_once_with(*RESERVATION_ARGS)
    assert result["ok"] is True
    assert result["channel"] == "whatsapp"
    assert result["attempted_channels"] == ["sms", "whatsapp"]


def test_whatsapp_falla_y_hace_fallback_a_sms(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "whatsapp")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)

    with (
        patch.object(service.whatsapp, "enviar_cancelacion_async", return_value={"ok": False, "error": "TwilioError"}) as send_whatsapp,
        patch.object(service.sms, "enviar_cancelacion_async", return_value={"ok": True, "provider_sid": "SM1"}) as send_sms,
    ):
        result = service.enviar_cancelacion_async("600111222", "Cliente")

    send_whatsapp.assert_called_once_with("600111222", "Cliente")
    send_sms.assert_called_once_with("600111222", "Cliente")
    assert result["ok"] is True
    assert result["channel"] == "sms"
    assert result["attempted_channels"] == ["whatsapp", "sms"]


def test_fallback_deshabilitado_no_se_intenta(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "sms")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", False)

    with (
        patch.object(service.sms, "enviar_cancelacion_async", return_value={"ok": False, "error": "TwilioError"}),
        patch.object(service.whatsapp, "enviar_cancelacion_async") as send_whatsapp,
    ):
        result = service.enviar_cancelacion_async("600111222", "Cliente")

    send_whatsapp.assert_not_called()
    assert result["ok"] is False
    assert result["attempted_channels"] == ["sms"]


def test_un_fallo_temporal_conserva_el_reintento_si_tambien_falla_el_fallback(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "whatsapp")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)

    with (
        patch.object(
            service.whatsapp,
            "enviar_cancelacion_async",
            return_value={"ok": False, "error": "TwilioError", "permanent": False},
        ),
        patch.object(
            service.sms,
            "enviar_cancelacion_async",
            return_value={"ok": False, "error": "canal_no_configurado", "permanent": True},
        ),
    ):
        result = service.enviar_cancelacion_async("600111222", "Cliente")

    assert result["ok"] is False
    assert result["permanent"] is False
    assert result["attempted_channels"] == ["whatsapp", "sms"]


def test_sin_canal_no_intenta_envios_ni_anuncia_aviso(monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "none")
    monkeypatch.setattr(Config, "SMS_ENABLED", True)
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", True)

    with (
        patch.object(service.sms, "enviar_comprobante_reserva_async") as send_sms,
        patch.object(service.whatsapp, "enviar_comprobante_reserva_async") as send_whatsapp,
    ):
        result = service.solicitar_comprobante_reserva(*RESERVATION_ARGS)

    send_sms.assert_not_called()
    send_whatsapp.assert_not_called()
    assert result == {
        "solicitado": False,
        "aceptado": False,
        "canal": None,
        "error": "canal_no_configurado",
    }
