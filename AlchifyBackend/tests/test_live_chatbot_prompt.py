from unittest.mock import MagicMock

from alchify.config import Config
from alchify.telephony import live as live_module
from alchify.telephony.live import ControladorTelefoniaLive
from alchify.core.prompts import crear_system_prompt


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

    assert "desde ese mensaje podrá modificar o cancelar la reserva" in instruction
    assert "comprobante con canal=WhatsApp" in instruction
    assert "el comprobante le llegará por WhatsApp" in instruction
    assert "no pronuncies el código de confirmación" in instruction


def test_despedida_no_anuncia_chatbot_cuando_esta_desactivado(monkeypatch):
    monkeypatch.setattr(Config, "WHATSAPP_CHATBOT_ENABLED", False)

    instruction = _crear_controlador(monkeypatch)

    assert "desde ese mensaje podrá modificar o cancelar la reserva" not in instruction


def test_comprobante_se_comunica_en_futuro_y_sin_frase_fija(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "el comprobante le llegará por ese canal" in instruction
    assert "no uses una locución fija" in instruction
    assert "no afirmes que ya fue entregado" in instruction
    assert "Te hemos enviado un comprobante" not in instruction


def test_confirmacion_final_no_debe_pronunciar_codigo(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "no pronuncies el código de confirmación" in instruction
    assert "sin mencionar códigos" in instruction


def test_gestion_completada_pregunta_si_puede_ayudar_cuando_no_cuelga(monkeypatch):
    monkeypatch.setattr(Config, "COLGAR_LLAMADA", False)

    instruction = _crear_controlador(monkeypatch)

    assert "¿Puedo ayudarte con algo más?" in instruction
    assert "mantenga abierta la llamada" not in instruction
    assert "espera la respuesta" in instruction


def test_gestion_completada_se_despide_cuando_cuelga(monkeypatch):
    monkeypatch.setattr(Config, "COLGAR_LLAMADA", True)

    instruction = _crear_controlador(monkeypatch)

    assert "despídete brevemente" in instruction
    assert "la llamada se cerrará automáticamente" in instruction


def test_accesibilidad_sin_fuente_debe_escalar_al_equipo(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "movilidad reducida" in instruction
    assert "solo confirma prestaciones que aparezcan expresamente" in instruction
    assert "debe confirmarlas el equipo del restaurante" in instruction
    assert "Nunca las deduzcas" in instruction


def test_regla_de_accesibilidad_tambien_es_invariante_del_prompt_general():
    instruction = crear_system_prompt()

    assert "baños adaptados" in instruction
    assert "exige también evidencia explícita" in instruction
    assert "debe confirmarlo el equipo del restaurante" in instruction


def test_barrera_de_accesibilidad_detecta_formulaciones_diversas():
    instrucciones = (
        "Si preguntan por accesibilidad o cualquier servicio que no aparezca, "
        "indica que el equipo del restaurante debe confirmarlo."
    )
    consultas = (
        "¿Tenéis acceso para silla de ruedas?",
        "¿El local es accesible?",
        "Voy con una persona con movilidad reducida",
        "¿Hay baños adaptados?",
        "Necesito acceso por discapacidad",
    )

    for consulta in consultas:
        correccion = live_module._correccion_accesibilidad_no_documentada(
            consulta, instrucciones
        )
        assert correccion is not None
        assert "debe confirmarlo" in correccion


def test_barrera_no_afecta_preguntas_ajenas_a_accesibilidad():
    instrucciones = "El equipo del restaurante debe confirmarlo."

    assert live_module._correccion_accesibilidad_no_documentada(
        "¿Tenéis aparcamiento?", instrucciones
    ) is None


def test_barrera_respeta_un_hecho_de_accesibilidad_documentado():
    instrucciones = (
        "El local dispone de acceso para silla de ruedas. "
        "Para cualquier otro servicio, el equipo del restaurante debe confirmarlo."
    )

    assert live_module._correccion_accesibilidad_no_documentada(
        "¿Hay acceso para silla de ruedas?", instrucciones
    ) is None


def test_prompt_prohibe_formato_24_horas_tambien_fuera_de_herramientas(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "TODAS las horas deben expresarse en formato coloquial español de 12 horas" in instruction
    assert "horas que calcules a partir de una petición relativa" in instruction
    assert "Nunca pronuncies ni muestres `HH:MM`" in instruction
    assert "exclusivamente datos técnicos para argumentos de herramientas" in instruction
    assert "`hora_para_voz`, usa exclusivamente ese texto" in instruction
    assert "`alternativas_para_voz`, usa exclusivamente esas expresiones" in instruction
    assert "21:00 «las nueve de la noche»" in instruction


def test_disponibilidad_positiva_no_repite_los_datos_de_reserva(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "di solo que hay disponibilidad" in instruction
    assert "no repitas fecha, hora, comensales ni zona" in instruction
    assert "Solo después de preparar la propuesta presenta una vez todos sus datos" in instruction


def test_saludo_dinamico_es_de_un_solo_uso(monkeypatch):
    monkeypatch.setattr(Config, "SALUDO_GRABACION", True)

    instruction = _crear_controlador(monkeypatch)

    assert "solo puede emitirse una vez" in instruction
    assert "aunque el cliente diga «hola» o «buenas», no vuelvas a saludar" in instruction
    assert "El cliente acaba de llamar: saluda de inmediato" not in instruction


def test_hora_actual_no_se_usa_ante_audio_dudoso_ni_se_anuncia_al_resolver_fechas(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "únicamente si el cliente pregunta expresamente" in instruction
    assert "usa el resultado internamente" in instruction
    assert "no anuncies la hora, la fecha ni el día actuales" in instruction
    assert "ruido, audio dudoso, muletillas, asentimientos o pausas" in instruction
