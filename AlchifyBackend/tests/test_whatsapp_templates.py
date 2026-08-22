from unittest.mock import patch

from alchify.messaging.whatsapp import enviar_cancelacion_async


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
