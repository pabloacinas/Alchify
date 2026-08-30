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
        "name": None,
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
    def __init__(self, reservations=None, available=True, create_result=None):
        self.reservations = list(reservations if reservations is not None else [_reservation()])
        self.available = available
        self.create_result = create_result
        self.cancel_calls = []
        self.modify_calls = []
        self.create_calls = []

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

    def crear_reserva_confirmada(self, *args, **kwargs):
        self.create_calls.append((args, kwargs))
        if self.create_result is not None:
            return self.create_result
        return {
            "ok": True,
            "fecha": args[0],
            "hora": args[1],
            "personas": args[2],
            "codigo_confirmacion": "NEW123",
        }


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


def test_saludo_inicial_ofrece_crear_reserva_sin_invocar_vertex():
    def vertex_no_debe_ejecutarse(*_args):
        raise AssertionError("Un saludo simple no necesita invocar Vertex")

    service = WhatsAppChatbotService(FakeReservations([]), interpreter=vertex_no_debe_ejecutarse)

    response, intent = service._process("Hola", "600111222", {}, [])

    assert intent == "greeting"
    assert "crear" in response
    assert "preguntas sobre el local" in response


def test_creacion_completa_exige_confirmacion_y_usa_el_telefono_remitente(monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "create",
            name="Ana García",
            date="2026-09-05",
            time="22:00",
            people=4,
            location="Terraza",
        ),
    )
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}

    proposal, intent = service._process(
        "Quiero reservar para cuatro el sábado a las diez en terraza, a nombre de Ana García",
        "whatsapp:+34600111222",
        state,
        [],
    )

    assert intent == "create"
    assert "¿Confirmas?" in proposal
    assert state["mode"] == "confirm_create"
    assert reservations.create_calls == []

    response, intent = service._process("Sí", "whatsapp:+34600111222", state, [])

    assert intent == "confirm"
    assert "Código de reserva: NEW123" in response
    args, kwargs = reservations.create_calls[0]
    assert args == ("2026-09-05", "22:00", 4, "Ana García", "600111222")
    assert kwargs == {"ubicacion_id": "2", "origen": "whatsapp"}
    assert state == {}


def test_creacion_recopila_datos_en_varios_turnos(monkeypatch):
    reservations = FakeReservations([])
    interpretations = iter([
        _interpretation("create"),
        _interpretation("unknown", date="2026-09-05"),
        _interpretation("unknown", time="22:00"),
        _interpretation("unknown", people=3),
        _interpretation("unknown", name="María López"),
        _interpretation("unknown", location="Terraza"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}

    messages = [
        service._process("Quiero reservar", "600111222", state, [])[0],
        service._process("El 5 de septiembre", "600111222", state, [])[0],
        service._process("A las diez", "600111222", state, [])[0],
        service._process("Para tres", "600111222", state, [])[0],
        service._process("María López", "600111222", state, [])[0],
        service._process("En terraza", "600111222", state, [])[0],
    ]

    assert "fecha" in messages[0]
    assert "hora" in messages[1]
    assert "cuántas personas" in messages[2]
    assert "nombre" in messages[3]
    assert "ubicación" in messages[4]
    assert "¿Confirmas?" in messages[5]
    assert state["proposal"]["nombre"] == "María López"


def test_creacion_selecciona_automaticamente_la_unica_ubicacion(monkeypatch):
    restaurant = SimpleNamespace(
        locations=({"id": "unica", "nombre": "Sala"},),
        max_party_size=20,
    )
    monkeypatch.setattr("alchify.messaging.chatbot.get_restaurant_config", lambda: restaurant)
    monkeypatch.setattr(
        "alchify.messaging.chatbot.normalizar_ubicacion",
        lambda value: {"id": "unica", "nombre": "Sala"} if str(value) == "unica" else None,
    )
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    service = WhatsAppChatbotService(
        FakeReservations([]),
        interpreter=lambda *_: _interpretation(
            "create", name="Luis", date="2026-09-05", time="21:00", people=2
        ),
    )
    state = {}

    response, _ = service._process("Quiero reservar", "600111222", state, [])

    assert "en Sala" in response
    assert state["proposal"]["ubicacion_id"] == "unica"


def test_faq_no_descarta_una_creacion_en_curso(monkeypatch):
    interpretations = iter([
        _interpretation("create", date="2026-09-05"),
        _interpretation("faq", answer="Sí, tenemos terraza."),
    ])
    service = WhatsAppChatbotService(FakeReservations([]), interpreter=lambda *_: next(interpretations))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    state = {}
    service._process("Quiero reservar el sábado", "600111222", state, [])
    saved = dict(state)

    response, intent = service._process("¿Tenéis terraza?", "600111222", state, [])

    assert intent == "faq"
    assert response == "Sí, tenemos terraza."
    assert state == saved


def test_rechazar_la_creacion_descarta_la_propuesta(monkeypatch):
    service = WhatsAppChatbotService(
        FakeReservations([]),
        interpreter=lambda *_: _interpretation(
            "create", name="Ana", date="2026-09-05", time="22:00", people=2, location="Terraza"
        ),
    )
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}
    service._process("Quiero reservar", "600111222", state, [])

    response, intent = service._process("No", "600111222", state, [])

    assert intent == "reject"
    assert "no crearé" in response
    assert state == {}


def test_cambio_de_disponibilidad_no_crea_y_conserva_los_datos(monkeypatch):
    reservations = FakeReservations(
        [],
        create_result={"ok": False, "reason": "sin_disponibilidad", "alternativas": ["22:30"]},
    )
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "create", name="Ana", date="2026-09-05", time="22:00", people=2, location="Terraza"
        ),
    )
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}
    service._process("Quiero reservar", "600111222", state, [])

    response, _ = service._process("Sí", "600111222", state, [])

    assert "no he creado la reserva" in response
    assert "22:30" in response
    assert state["mode"] == "collect_create"
    assert state["data"]["nombre"] == "Ana"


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


def test_reintento_del_messagesid_no_duplica_una_creacion(db_session, monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "create", name="Ana", date="2026-09-05", time="22:00", people=2, location="Terraza"
        ),
    )
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.messaging.chatbot.validar_fecha_hora_live", lambda date, time: (True, time))
    service.process_message(
        phone="whatsapp:+34600111222",
        body="Quiero reservar",
        message_sid="SM-propuesta",
    )

    first = service.process_message(
        phone="whatsapp:+34600111222",
        body="Sí",
        message_sid="SM-confirmacion",
    )
    duplicate = service.process_message(
        phone="whatsapp:+34600111222",
        body="Sí",
        message_sid="SM-confirmacion",
    )

    assert len(reservations.create_calls) == 1
    assert first["duplicate"] is False
    assert duplicate == {"response": first["response"], "duplicate": True}
