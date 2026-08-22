from alchify.messaging.sms import _construir_comprobante_reserva


def test_comprobante_sms_es_gsm7_de_un_solo_segmento_e_incluye_ubicacion():
    mensaje = _construir_comprobante_reserva(
        "Jose Ramon del Valle con un nombre largo",
        "21/08/2026",
        "22:00",
        7,
        "111899",
        "Terraza",
    )

    assert "Terraza" in mensaje
    assert "Codigo 111899" in mensaje
    assert len(mensaje) <= 160
    assert all(ord(caracter) < 128 for caracter in mensaje)
