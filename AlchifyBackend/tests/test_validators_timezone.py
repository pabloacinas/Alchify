from datetime import datetime, timezone

from alchify.reservations.validators import validar_fecha_hora_live


def test_live_rechaza_hora_pasada_al_recibir_ahora_en_utc():
    # 20:27 UTC son las 22:27 en Madrid durante agosto.
    ok, reason = validar_fecha_hora_live(
        "2026-08-19",
        "21:30",
        ahora=datetime(2026, 8, 19, 20, 27, tzinfo=timezone.utc),
    )

    assert ok is False
    assert "ya ha transcurrido" in reason
