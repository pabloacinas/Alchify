import pytest

from alchify.voice.live.response_policy import public_tool_payload


@pytest.mark.parametrize("tool", ["comprobar_disponibilidad", "preparar_reserva", "preparar_modificacion", "confirmar_reserva"])
def test_notice_payload_does_not_report_table_availability(tool):
    internal = {
        "estado": "antelacion_insuficiente", "exito": False, "disponible": False,
        "hora": "22:30", "hora_para_voz": "las diez y media de la noche",
        "alternativas": ["23:00"], "alternativas_para_voz": ["las once de la noche"],
        "transferencia_disponible": True,
    }
    visible = public_tool_payload(tool, internal)
    assert "disponible" not in visible
    assert visible["estado"] == "antelacion_insuficiente"
    assert visible["exito"] is False
    assert visible["alternativas_para_voz"] == ["las once de la noche"]
    assert visible["transferencia_disponible"] is True
    assert internal["disponible"] is False
    assert internal["alternativas"] == ["23:00"]


@pytest.mark.parametrize("status,available", [("disponible", True), ("sin_disponibilidad", False)])
def test_real_table_availability_is_preserved(status, available):
    result = public_tool_payload("comprobar_disponibilidad", {"estado": status, "disponible": available})
    assert result["disponible"] is available
