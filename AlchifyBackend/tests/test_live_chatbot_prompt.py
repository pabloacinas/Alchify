from unittest.mock import MagicMock

from alchify.config import Config
from alchify.telephony import live as live_module
from alchify.telephony.live import ControladorTelefoniaLive


def _crear_controlador(monkeypatch):
    captured = {}

    def fake_config(instruction, *, tools):
        captured["instruction"] = instruction
        return object()

    monkeypatch.setattr(live_module, "crear_configuracion_live", fake_config)
    monkeypatch.setattr(live_module, "obtener_cliente_live", lambda: object())
    monkeypatch.setattr(live_module, "GeminiLiveSession", MagicMock())
    ControladorTelefoniaLive(
        MagicMock(),
        "stream-test",
        "684633443",
        None,
        "",
        "",
        logger=lambda *_: None,
    )
    return captured["instruction"]


def test_despedida_anuncia_gestion_por_whatsapp_solo_con_chatbot(monkeypatch):
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", True)

    instruction = _crear_controlador(monkeypatch)

    assert "modificar o cancelar su reserva directamente desde WhatsApp" in instruction
    assert "comprobante con canal=WhatsApp" in instruction


def test_despedida_no_anuncia_chatbot_cuando_esta_desactivado(monkeypatch):
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", False)

    instruction = _crear_controlador(monkeypatch)

    assert "modificar o cancelar su reserva directamente desde WhatsApp" not in instruction


def test_prompt_prohibe_formato_24_horas_tambien_fuera_de_herramientas(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "TODAS las horas deben expresarse en formato coloquial español de 12 horas" in instruction
    assert "horas que calcules a partir de una petición relativa" in instruction
    assert "Nunca pronuncies ni muestres `HH:MM`" in instruction
    assert "Cuando exista `hora_para_voz`, usa exactamente ese texto" in instruction
