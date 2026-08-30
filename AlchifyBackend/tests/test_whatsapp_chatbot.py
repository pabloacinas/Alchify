from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from alchify.database.repository import PostgresRepository
from alchify.messaging import chatbot as chatbot_module
from alchify.messaging.chatbot import WhatsAppChatbotService


def _interpretation(intent, **fields):
    return {
        "intent": intent,
        "reservation_code": None,
        "date": None,
        "time": None,
        "people": None,
        "location": None,
        "answer": None,
        **fields,
    }


def _reservation(reservation_id=1, code="ABC123"):
    return {
        "id": reservation_id,
        "fecha": "2026-09-04",
        "hora": "21:00",
        "personas": 2,
        "ubicacion_id": "1",
        "codigo_confirmacion": code,
        "actualizado_en": datetime(2026, 8, 30, 10, 0, tzinfo=timezone.utc),
    }


class FakeReservations:
    def __init__(self, reservations=None, available=True):
        self.reservations = list(reservations if reservations is not None else [_reservation()])
        self.available = available
        self.cancel_calls = []
        self.modify_calls = []

    def obtener_reservas_activas_por_telefono(self, phone):
        return list(self.reservations)

    def encontrar_combinacion_mesas_disponibles(self, *args, **kwargs):
        return [1] if self.available else []

    def buscar_huecos_alternativos(self, *args, **kwargs):
        return ["22:00"] if not self.available else []

    def cancelar_reserva(self, *args, **kwargs):
        self.cancel_calls.append((args, kwargs))
        return "cancelada"

    def modificar_reserva_confirmada(self, *args, **kwargs):
        self.modify_calls.append((args, kwargs))
        return {"ok": True, "codigo_confirmacion": "NEW456"}


def test_responde_preguntas_sin_consultar_ni_mutar_reservas():
    reservations = FakeReservations()
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("faq", answer="Abrimos de miércoles a domingo."),
    )

    response, intent = service._process("¿Cuándo abrís?", "600111222", {}, [])

    assert intent == "faq"
    assert response == "Abrimos de miércoles a domingo."
    assert reservations.cancel_calls == []
    assert reservations.modify_calls == []


def test_interprete_vertex_exige_una_respuesta_json_estructurada(monkeypatch):
    generate = MagicMock(return_value=SimpleNamespace(text=(
        '{"intent":"consult","reservation_code":null,"date":null,"time":null,'
        '"people":null,"location":null,"answer":null}'
    )))
    monkeypatch.setattr(
        chatbot_module,
        "_vertex_client",
        SimpleNamespace(models=SimpleNamespace(generate_content=generate)),
    )
    service = WhatsAppChatbotService(FakeReservations())

    result = service._interpret_with_vertex("Consulta mi reserva", {}, [])

    assert result["intent"] == "consult"
    call = generate.call_args
    assert call.kwargs["model"] == chatbot_module.Config.GEMINI_WHATSAPP_MODEL
    assert call.kwargs["config"].response_mime_type == "application/json"
    assert call.kwargs["config"].response_json_schema == chatbot_module.INTERPRETATION_SCHEMA


def test_interprete_vertex_reintenta_si_la_respuesta_json_llega_truncada(monkeypatch):
    generate = MagicMock(side_effect=[
        SimpleNamespace(text='{"intent":"faq","answer":"respuesta incompleta'),
        SimpleNamespace(text=(
            '{"intent":"faq","reservation_code":null,"date":null,"time":null,'
            '"people":null,"location":null,"answer":"respuesta válida"}'
        )),
    ])
    monkeypatch.setattr(
        chatbot_module,
        "_vertex_client",
        SimpleNamespace(models=SimpleNamespace(generate_content=generate)),
    )
    service = WhatsAppChatbotService(FakeReservations())

    result = service._interpret_with_vertex("Hola", {}, [])

    assert result["answer"] == "respuesta válida"
    assert generate.call_count == 2


def test_interprete_vertex_no_propaga_json_invalido_despues_del_reintento(monkeypatch):
    generate = MagicMock(return_value=SimpleNamespace(text='{"intent":"faq","answer":"incompleto'))
    monkeypatch.setattr(
        chatbot_module,
        "_vertex_client",
        SimpleNamespace(models=SimpleNamespace(generate_content=generate)),
    )
    service = WhatsAppChatbotService(FakeReservations())

    result = service._interpret_with_vertex("Hola", {}, [])

    assert result["intent"] == "unknown"
    assert generate.call_count == 2


def test_modificacion_exige_confirmacion_posterior(monkeypatch):
    reservations = FakeReservations()
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "modify", date="2026-09-05", time="22:00", people=4, location="Terraza"
        ),
    )
    monkeypatch.setattr(
        "alchify.messaging.chatbot.validar_fecha_hora_live",
        lambda date, time: (True, time),
    )
    state = {}

    proposal, _ = service._process("Cámbiala al sábado a las diez para cuatro en terraza", "600111222", state, [])

    assert "¿Confirmas?" in proposal
    assert state["mode"] == "confirm_modify"
    assert reservations.modify_calls == []

    confirmed, intent = service._process("Sí", "600111222", state, [])

    assert intent == "confirm"
    assert "NEW456" in confirmed
    args, kwargs = reservations.modify_calls[0]
    assert args[:4] == (1, "2026-09-05", "22:00", 4)
    assert kwargs["nueva_ubicacion"] == "2"
    assert kwargs["origen"] == "whatsapp"
    assert kwargs["version_esperada"] == "2026-08-30T10:00:00+00:00"
    assert state == {}


def test_cancelacion_natural_exige_confirmacion_y_conserva_version():
    reservations = FakeReservations()
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("cancel"),
    )
    state = {}

    proposal, _ = service._process("Quiero cancelar mi reserva", "600111222", state, [])
    assert "¿Confirmas?" in proposal
    assert reservations.cancel_calls == []

    response, _ = service._process("confirmo", "600111222", state, [])

    assert "cancelada correctamente" in response
    args, kwargs = reservations.cancel_calls[0]
    assert args == (1,)
    assert kwargs == {
        "origen": "whatsapp",
        "version_esperada": "2026-08-30T10:00:00+00:00",
    }


def test_confirmacion_natural_no_limitada_a_una_lista_de_palabras():
    reservations = FakeReservations()
    interpretations = iter([
        _interpretation("cancel"),
        _interpretation("confirm"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    state = {}
    service._process("Quiero anular la reserva", "600111222", state, [])

    response, intent = service._process("Sí, hazlo por favor", "600111222", state, [])

    assert intent == "confirm"
    assert "cancelada correctamente" in response
    assert len(reservations.cancel_calls) == 1


def test_rechazar_propuesta_no_modifica_la_reserva(monkeypatch):
    reservations = FakeReservations()
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("modify", time="22:00"),
    )
    monkeypatch.setattr(
        "alchify.messaging.chatbot.validar_fecha_hora_live",
        lambda date, time: (True, time),
    )
    state = {}
    service._process("Cámbiala a las diez", "600111222", state, [])

    response, intent = service._process("No", "600111222", state, [])

    assert intent == "reject"
    assert "no haré ningún cambio" in response
    assert reservations.modify_calls == []
    assert state == {}


def test_varias_reservas_obligan_a_elegir_un_codigo():
    reservations = FakeReservations([_reservation(1, "ABC123"), _reservation(2, "DEF456")])
    interpretations = iter([
        _interpretation("cancel"),
        _interpretation("unknown", reservation_code="DEF456"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    state = {}

    selection, _ = service._process("Quiero cancelar", "600111222", state, [])
    proposal, _ = service._process("DEF456", "600111222", state, [])

    assert "ABC123" in selection and "DEF456" in selection
    assert state["reservation_id"] == 2
    assert "¿Confirmas?" in proposal


def test_codigo_ajeno_al_telefono_no_se_puede_gestionar():
    reservations = FakeReservations([_reservation(1, "ABC123")])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("cancel", reservation_code="ZZZ999"),
    )

    response, _ = service._process("Cancela ZZZ999", "600111222", {}, [])

    assert "no corresponde" in response
    assert reservations.cancel_calls == []


def test_comando_cancelar_con_codigo_conserva_el_atajo_sin_vertex():
    reservations = FakeReservations([_reservation(1, "123456")])

    def vertex_no_debe_ejecutarse(*_args):
        raise AssertionError("El comando rápido no debe invocar Vertex")

    service = WhatsAppChatbotService(reservations, interpreter=vertex_no_debe_ejecutarse)

    response, intent = service._process("CANCELAR 123456", "600111222", {}, [])

    assert intent == "fast_cancel"
    assert "cancelada correctamente" in response
    assert len(reservations.cancel_calls) == 1


def test_sin_disponibilidad_no_crea_una_propuesta_confirmable(monkeypatch):
    reservations = FakeReservations(available=False)
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("modify", time="22:00"),
    )
    monkeypatch.setattr(
        "alchify.messaging.chatbot.validar_fecha_hora_live",
        lambda date, time: (True, time),
    )
    state = {}

    response, _ = service._process("A las diez", "600111222", state, [])

    assert "No hay disponibilidad" in response
    assert "22:00" in response
    assert state["mode"] == "collect_modify"
    assert reservations.modify_calls == []


def test_version_de_reserva_compara_el_instante_y_no_el_offset():
    actual = datetime(2026, 8, 30, 10, 0, tzinfo=timezone.utc)

    assert PostgresRepository._version_coincide(actual, "2026-08-30T12:00:00+02:00")
    assert not PostgresRepository._version_coincide(actual, "2026-08-30T12:00:01+02:00")


def test_messagesid_se_deduplica_en_postgresql(db_session):
    service = WhatsAppChatbotService(
        FakeReservations(),
        interpreter=lambda *_: _interpretation("faq", answer="Respuesta de prueba"),
    )

    first = service.process_message(
        phone="whatsapp:+34600111222",
        body="Hola",
        message_sid="SM-deduplicado",
    )
    second = service.process_message(
        phone="whatsapp:+34600111222",
        body="Hola",
        message_sid="SM-deduplicado",
    )

    assert first["duplicate"] is False
    assert second == {"response": "Respuesta de prueba", "duplicate": True}
