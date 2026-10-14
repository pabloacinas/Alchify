from unittest.mock import MagicMock

import pytest

from alchify.config import Config
from alchify.telephony import live as live_module
from alchify.telephony.live import ControladorTelefoniaLive
from alchify.core.prompts import crear_system_prompt, reservation_request_rule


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


@pytest.mark.parametrize("required", [False, True])
@pytest.mark.parametrize("mode", ["complete", "integrated"])
def test_politica_de_solicitudes_se_comparte_sin_alterar_otros_modos(monkeypatch, required, mode):
    from alchify.core.prompts import build_live_system_instruction
    from alchify.restaurant.runtime import get_restaurant_config
    monkeypatch.setattr(Config, "DATABASE_URL", "")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", mode)
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", required)

    general = crear_system_prompt()
    live = build_live_system_instruction(
        carta_md="", horario_md="", restaurant=get_restaurant_config(),
        caller_phone="600123456", dynamic_greeting=False,
    )
    enabled = required and mode == "complete"

    assert ("[MODO SOLICITUD" in general) is enabled
    assert ("[MODO SOLICITUD" in live) is enabled
    if enabled:
        rule = reservation_request_rule("whatsapp")
        assert general.count(rule) == live.count(rule) == 1
        assert "Desde el primer turno no asegures disponibilidad" in live
        assert "ese consentimiento no confirma una mesa" in general
    # El resultado de las herramientas manda incluso si la política cambia
    # después de iniciar la llamada.
    assert "requiere_confirmacion_restaurante=true" in live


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
    assert "confirma solo los que figuren expresamente" in instruction
    assert "debe confirmarlo el equipo del restaurante" in instruction
    assert "nunca inventes prestaciones" in instruction


def test_regla_de_accesibilidad_tambien_es_invariante_del_prompt_general():
    instruction = crear_system_prompt()

    assert "baños adaptados" in instruction
    assert "Si el cliente pregunta por prestaciones" in instruction
    assert "sin convertir esa mención en una consulta" in instruction
    assert "debe confirmarlo el equipo del restaurante" in instruction


def test_prompt_live_incluye_lectura_de_horas_sin_documento_en_bucket(monkeypatch):
    from alchify.restaurant import documents

    monkeypatch.setattr(documents, "current_documents_context", lambda: "")
    instruction = _crear_controlador(monkeypatch)

    assert instruction.count("IMPORTANTE PARA VOZ:") == 1
    assert "Nunca leas literalmente las horas técnicas del horario." in instruction
    for example in (
        "10:00 = las diez de la mañana", "17:00 = las cinco de la tarde",
        "19:00 = las siete de la tarde", "00:00 = las doce de la noche",
        "13:00 = la una de la tarde", "15:30 = las tres y media de la tarde",
        "20:30 = las ocho y media de la noche", "23:00 = las once de la noche",
    ):
        assert example in instruction
    assert "usa `hora_para_voz`" in instruction
    assert "usa `alternativas_para_voz`" in instruction


def test_reglas_de_lectura_de_horas_solo_se_anaden_al_prompt_de_voz():
    assert "IMPORTANTE PARA VOZ:" in crear_system_prompt(modo_voz_live=True)
    assert "IMPORTANTE PARA VOZ:" not in crear_system_prompt()


def test_prompt_no_duplica_el_horario_recibido_del_arranque():
    from alchify.restaurant.schedule import schedule_context

    horario = schedule_context()
    instruction = crear_system_prompt("", horario, modo_voz_live=True)

    assert instruction.count(horario) == 1
    assert crear_system_prompt("", "HORARIO ANTIGUO") == crear_system_prompt()


def test_prompt_conserva_horario_si_la_plantilla_no_tiene_placeholder():
    from dataclasses import replace
    from alchify.restaurant.runtime import configure_restaurant, get_restaurant_config
    from alchify.restaurant.schedule import schedule_context

    configure_restaurant(replace(
        get_restaurant_config(),
        system_prompt_template="Eres {assistant_name}. {documents_context}",
    ))
    horario = schedule_context()

    assert crear_system_prompt("", horario).count(horario) == 1


def test_disponibilidad_positiva_no_repite_los_datos_de_reserva(monkeypatch):
    instruction = _crear_controlador(monkeypatch)

    assert "Tras recibir disponibilidad real comprobada" in instruction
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


@pytest.mark.parametrize("minutes", [0, 30, 60])
@pytest.mark.parametrize("transfer_enabled", [False, True])
def test_prompt_live_comunica_minimo_real_y_permite_transferencia(monkeypatch, minutes, transfer_enabled):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", minutes)
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", transfer_enabled)

    instruction = _crear_controlador(monkeypatch)

    if minutes:
        assert f"Por teléfono no puedo reservar con menos de {minutes} minutos" in instruction
        assert "las herramientas deciden cuándo corresponde" in instruction
    else:
        assert "ANTELACIÓN MÍNIMA POR TELÉFONO:" not in instruction
    if transfer_enabled:
        assert "indica grupo_supera_limite o antelacion_insuficiente" in instruction
    assert "No deduzcas este motivo a partir de sin_disponibilidad" in instruction


@pytest.mark.parametrize("limit", [0, 15, 20])
def test_prompt_distingue_maximo_permitido_y_umbral_de_grupos(monkeypatch, limit):
    from alchify.assistant_policy import grupo_supera_limite_asistente
    monkeypatch.setattr(Config, "ASSISTANT_MAX_PARTY_SIZE", limit)
    instruction = _crear_controlador(monkeypatch)
    if limit:
        assert f"máximo para gestionar reservas por este medio es {limit - 1} personas" in instruction
        assert f"para grupos de {limit} personas o más" in instruction
        assert not grupo_supera_limite_asistente(limit - 1)
        assert grupo_supera_limite_asistente(limit)
    else:
        assert "GRUPOS GRANDES:" not in instruction
        assert not grupo_supera_limite_asistente(100)


@pytest.mark.parametrize("transfer", [False, True])
def test_bloqueo_de_grupo_comunica_umbral_del_resultado(transfer):
    from alchify.voice.live.response_policy import correction_after_tool_failure
    correction = correction_after_tool_failure("comprobar_disponibilidad", {
        "estado": "grupo_supera_limite", "limite": 15,
        "transferencia_disponible": transfer,
    })
    assert "Para grupos de 15 personas o más" in correction
    assert "grupos de ese tamaño" not in correction
    assert ("¿Quieres que te pase" in correction) is transfer
