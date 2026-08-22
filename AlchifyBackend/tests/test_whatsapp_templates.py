from unittest.mock import patch

from alchify.messaging.whatsapp import _construir_comprobante_reserva, _normalizar_telefono, enviar_cancelacion_async


def test_comprobante_indica_el_comando_de_cancelacion_con_su_codigo():
    mensaje = _construir_comprobante_reserva("Alfredo", "2026-08-22", "22:00", 2, "010591", "Comedor")

    assert "Tu código de reserva es: 010591." in mensaje
    assert "responde CANCELAR 010591 a este mensaje." in mensaje


def test_normalizar_telefono_acepta_el_prefijo_de_twilio_whatsapp():
    assert _normalizar_telefono("whatsapp:+34600111222") == "+34600111222"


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
        '{"1": "Jose Ramon"}',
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
    assert "Reserva cancelada, Jose Ramon" in mensaje
