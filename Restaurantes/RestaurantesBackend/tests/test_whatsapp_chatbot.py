from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

from alchify.database.repository import PostgresRepository
from alchify.database.models import WhatsAppChatSession
from alchify.whatsapp_chatbot import WhatsAppChatbotService
from alchify.whatsapp_chatbot import contracts as chatbot_contracts
from alchify.whatsapp_chatbot import interpreter as chatbot_interpreter
from alchify.whatsapp_chatbot import reservation_flows as chatbot_flows
from alchify.whatsapp_chatbot import selection as chatbot_selection
from alchify.whatsapp_chatbot.session_store import WhatsAppSessionStore
from alchify.whatsapp_chatbot.agent import WhatsAppConversationAgent
from alchify.whatsapp_chatbot.service import _truncate_response

chatbot_module = chatbot_interpreter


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
        self.availability_calls = []

    def obtener_reservas_activas_por_telefono(self, phone):
        return list(self.reservations)

    def consultar_disponibilidad_reservas(self, *args, **kwargs):
        self.availability_calls.append((args, kwargs))
        return {
            "available": self.available,
            "alternatives": [] if self.available else ["22:00"],
        }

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


def _allow_whatsapp_datetime(monkeypatch):
    """Validador determinista que conserva la semántica AM/PM de producción."""
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda value: (True, value),
    )

    def validate(_date, value, *, explicit_meridiem=None):
        hour, minute = map(int, str(value).split(":"))
        if explicit_meridiem in {"am", "pm"} and not 1 <= hour <= 12:
            return False, f"La hora indicada con {explicit_meridiem.upper()} no es válida."
        if explicit_meridiem == "pm" and hour < 12:
            hour += 12
        elif explicit_meridiem == "am" and hour == 12:
            hour = 0
        return True, f"{hour:02d}:{minute:02d}"

    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        validate,
    )


def test_creacion_pm_multiturno_canoniza_y_descarta_meridiem(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}

    first, _ = service._process(
        "Mañana a las 10:15 PM", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="10:15", time_meridiem="pm"),
    )
    second, _ = service._process(
        "4", "600111222", state, [],
        _interpretation("unknown", people=4, time_meridiem="pm"),
    )
    third, _ = service._process("Luis", "600111222", state, [], _interpretation("unknown", name="Luis"))
    proposal, _ = service._process(
        "Terraza", "600111222", state, [], _interpretation("unknown", location="Terraza")
    )

    assert "personas" in first.casefold()
    assert "nombre" in second.casefold()
    assert "ubicación" in third.casefold()
    assert "22:15" in proposal
    assert state["proposal"]["hora"] == "22:15"
    assert "time_meridiem" not in state.get("data", {})


def test_creacion_pm_en_un_mensaje_genera_22_15(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}

    proposal, _ = service._process(
        "Quiero reservar mañana a las 10:15 PM para 4 personas, a nombre de Luis, en Terraza",
        "600111222", state, [],
        _interpretation(
            "create", name="Luis", date="2099-01-01", time="10:15",
            time_meridiem="pm", people=4, location="Terraza",
        ),
    )

    assert "22:15" in proposal
    assert state["proposal"]["hora"] == "22:15"


def test_hora_24h_no_hereda_pm_inferido_por_modelo(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}

    response, _ = service._process(
        "Mañana a las 22:15", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="22:15", time_meridiem="pm"),
    )

    assert "personas" in response.casefold()
    assert state["data"]["hora"] == "22:15"
    assert "time_meridiem" not in state["data"]


def test_cambiar_hora_pm_por_24h_sustituye_el_meridiem(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}
    service._process(
        "Mañana a las 10:15 PM", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="10:15", time_meridiem="pm"),
    )

    service._process(
        "Mejor a las 22:15", "600111222", state, [],
        _interpretation("unknown", time="22:15", time_meridiem="pm"),
    )

    assert state["data"]["hora"] == "22:15"
    assert "time_meridiem" not in state["data"]


def test_12_30_pm_sigue_siendo_12_30(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}
    service._process(
        "Mañana a las 12:30 PM", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="12:30", time_meridiem="pm"),
    )

    assert state["data"]["hora"] == "12:30"
    assert "time_meridiem" not in state["data"]


def test_am_multiturno_no_se_reaplica(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}
    service._process(
        "Mañana a las 10:15 AM", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="10:15", time_meridiem="am"),
    )
    response, _ = service._process(
        "4", "600111222", state, [], _interpretation("unknown", people=4, time_meridiem="am")
    )

    assert "nombre" in response.casefold()
    assert state["data"]["hora"] == "10:15"
    assert "time_meridiem" not in state["data"]


def test_reset_elimina_fecha_hora_y_meridiem_temporales(monkeypatch):
    _allow_whatsapp_datetime(monkeypatch)
    service = WhatsAppChatbotService(FakeReservations([]))
    state = {}
    service._process(
        "Mañana a las 10:15 PM", "600111222", state, [],
        _interpretation("create", date="2099-01-01", time="10:15", time_meridiem="pm"),
    )

    service._process("reset", "600111222", state, [], _interpretation("reset"))

    assert state == {}


def test_interpretacion_malformada_degrada_sin_ejecutar_reservas():
    reservations = FakeReservations()
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: ["respuesta inválida"])

    response, intent = service._process("Haz una reserva", "600111222", {}, [])

    assert intent == "unknown"
    assert "Puedo informarte" in response
    assert reservations.create_calls == []


def test_busqueda_whatsapp_filtra_nombre_sin_tildes_dentro_del_remitente():
    reservations = FakeReservations([
        {**_reservation(1, "ABC123"), "nombre": "José-Luis"},
        {**_reservation(2, "ABC124"), "nombre": "María"},
    ])
    service = WhatsAppChatbotService(reservations)

    result = service._tool_list_owned("600111222", "Jose Luis")

    assert result["total"] == 1
    assert result["items"][0]["codigo"] == "ABC123"


def test_busqueda_whatsapp_no_expone_filtro_de_telefono_arbitrario():
    declaration = next(
        item for item in WhatsAppConversationAgent._declarations()[0].function_declarations
        if item.name == "listar_reservas_activas"
    )

    assert set(declaration.parameters_json_schema["properties"]) == {"nombre"}


def test_slots_malformados_de_gemini_se_descartan_o_normalizan():
    normalized = chatbot_contracts.normalizar_interpretacion({
        "intent": "modify",
        "intent_explicit": "sí",
        "date": "2026-02-31",
        "time": "23:00:00",
        "people": "cuatro",
        "reservation_reference": {"ordinal": "primera", "time": "99:00"},
        "slot_evidence": {"time": "23:00"},
    })

    assert normalized["intent"] == "modify"
    assert normalized["intent_explicit"] is False
    assert normalized["date"] is None
    assert normalized["time"] == "23:00"
    assert normalized["people"] is None
    assert normalized["reservation_reference"]["ordinal"] is None
    assert normalized["reservation_reference"]["time"] is None


def test_rate_limit_corta_antes_de_invocar_el_interprete():
    class RateLimitedStore:
        def ensure(self, *_args):
            return None

        def is_rate_limited(self, *_args):
            return True

        def persist_limited(self, *_args):
            return {"response": "límite", "duplicate": False, "intent": "rate_limited"}

    interpreter = MagicMock(side_effect=AssertionError("No debe llamar a Gemini"))
    service = WhatsAppChatbotService(FakeReservations(), interpreter=interpreter, session_store=RateLimitedStore())

    result = service.process_message(phone="whatsapp:+34600111222", body="Hola", message_sid="SM-rate")

    assert result["intent"] == "rate_limited"
    interpreter.assert_not_called()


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
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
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

    response, intent = service._process("Sí", "whatsapp:+34600111222", state, [], _interpretation("confirm"))

    assert intent == "confirm"
    assert "Código de reserva: NEW123" in response
    args, kwargs = reservations.create_calls[0]
    assert args == ("2026-09-05", "22:00", 4, "Ana García", "600111222")
    assert kwargs["ubicacion_id"] == "2"
    assert kwargs["origen"] == "whatsapp"
    assert isinstance(kwargs["operation_key"], str) and kwargs["operation_key"]
    assert state == {}


def test_whatsapp_grupo_grande_no_consulta_mesas_y_puede_retomarse(monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "create", name="Ana García", date="2026-09-05", time="22:00",
            people=20, location="Terraza",
        ),
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}

    response, _ = service._process("Reserva para 20", "whatsapp:+34600111222", state, [])

    assert "contacta directamente" in response.lower()
    assert reservations.availability_calls == []
    assert state["mode"] == "collect_create"
    assert state["data"]["personas"] == 20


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
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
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
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.get_restaurant_config", lambda: restaurant)
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.normalizar_ubicacion",
        lambda value: {"id": "unica", "nombre": "Sala"} if str(value) == "unica" else None,
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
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
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    state = {}
    service._process("Quiero reservar el sábado", "600111222", state, [])
    saved = dict(state)

    response, intent = service._process("¿Tenéis terraza?", "600111222", state, [])

    assert intent == "faq"
    assert response == "Sí, tenemos terraza."
    assert state == saved


def test_intencion_explicita_reemplaza_creacion_en_curso():
    """Una orden nueva no puede quedar secuestrada por collect_create."""
    reservations = FakeReservations([_reservation(1, "767436")])
    interpretations = iter([
        _interpretation("create"),
        _interpretation("modify", reservation_code="767436"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    state = {}

    service._process("Quiero reservar", "600111222", state, [])
    response, intent = service._process("Quiero modificar la reserva 767436", "600111222", state, [])

    assert intent == "modify"
    assert state["mode"] == "collect_modify"
    assert state["reservation_id"] == 1
    assert "Qué quieres cambiar" in response


def test_faq_suspende_y_conserva_referencia_para_modificar(monkeypatch):
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    reservations = FakeReservations([_reservation(1, "ABC123")])
    interpretations = iter([
        _interpretation("modify", reservation_code="ABC123"),
        _interpretation("faq", answer="Abrimos a las 20:00."),
        _interpretation("modify", time="22:00"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    state = {}

    service._process("Quiero cambiar ABC123", "600111222", state, [])
    faq, _ = service._process("¿Qué horario tenéis?", "600111222", state, [])
    response, intent = service._process("mejor a las diez", "600111222", state, [])

    assert faq == "Abrimos a las 20:00."
    assert intent == "modify"
    assert state["reservation_id"] == 1
    assert "¿Confirmas?" in response or "disponibilidad" in response.lower()


def test_consulta_selecciona_una_reserva_y_la_reutiliza():
    reservations = FakeReservations([_reservation(1, "ABC123"), _reservation(2, "DEF456")])
    interpretations = iter([
        _interpretation("consult", reservation_code="DEF456"),
        _interpretation("consult"),
        _interpretation("modify", time="22:00"),
    ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    state = {}

    first, _ = service._process("consulta DEF456", "600111222", state, [])
    second, _ = service._process("¿y cuántos somos?", "600111222", state, [])
    service._process("cámbiala a las diez", "600111222", state, [])

    assert "DEF456" in first and "DEF456" in second
    assert state["reservation_id"] == 2


def test_hora_con_am_nunca_se_convierte_a_pm(monkeypatch):
    from alchify.reservations.validators import validar_fecha_hora_live

    monkeypatch.setattr(
        "alchify.reservations.validators.validar_fecha_live",
        lambda *_args: (True, datetime(2026, 9, 5)),
    )
    monkeypatch.setattr(
        "alchify.reservations.validators.hora_en_horario_cocina",
        lambda hora, *_args: hora == "16:00",
    )

    ok, value = validar_fecha_hora_live("2026-09-05", "04:00", explicit_meridiem="am")

    assert not ok
    assert "horario" in str(value).lower()


def test_errores_internos_de_dominio_no_llegan_al_cliente(monkeypatch):
    service = WhatsAppChatbotService(FakeReservations([]))
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda *_args: (False, "Error: Consulta tu contexto (horario del restaurante) para indicarle al cliente..."),
    )
    response = service._prepare_create(_interpretation("create", date="2026-09-05"), {})

    assert "consulta tu contexto" not in response.casefold()
    assert "prompt" not in response.casefold()


def test_una_respuesta_faq_interna_no_llega_al_cliente():
    service = WhatsAppChatbotService(
        FakeReservations(),
        interpreter=lambda *_: _interpretation("faq", answer="Consulta tu contexto (horario del restaurante)..."),
    )

    response, _ = service._process("¿Cuándo abrís?", "600111222", {}, [])

    assert "contexto" not in response.casefold()


def test_export_real_recorrido_multiturno_con_interrupciones(monkeypatch):
    first = _reservation(1, "767436")
    first["nombre"] = "Juanfran"
    second = _reservation(2, "076562")
    second.update({"fecha": "2026-09-05", "hora": "14:30", "personas": 7, "nombre": "Pablo"})
    reservations = FakeReservations([first, second])
    interpretations = iter([
        _interpretation("create"),
        _interpretation("unknown", date="2026-09-05", time="22:30"),
        _interpretation("unknown", people=8),
            _interpretation("unknown", name="Julio"),
            _interpretation("faq", answer="La terraza está al aire libre."),
            _interpretation("unknown", location="Terraza"),
            _interpretation("confirm"),
            _interpretation("modify", reservation_code="767436"),
            _interpretation("faq", answer="Abrimos hasta las 23:00."),
            _interpretation("modify", people=10),
            _interpretation("unknown"),
            _interpretation("reject"),
            _interpretation("consult", reservation_code="767436"),
            _interpretation("consult"),
            _interpretation("create"),
            _interpretation("modify", reservation_code="076562"),
            _interpretation("cancel"),
            _interpretation("reject"),
        ])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}

    transcript = []
    for body in (
        "Quiero hacer una reserva",
        "Para el día 5 a las 22:30",
        "8",
        "Julio",
        "¿Qué diferencia hay entre las zonas?",
        "Terraza",
        "Sí",
        "Quiero modificar la reserva 767436",
        "¿Qué horario tenéis?",
        "Vamos a ser 10",
        "¿Qué cambio?",
        "No",
        "Dime los datos de 767436",
        "¿Y a nombre de quién está?",
        "Quiero crear otra reserva",
        "Mejor modifica la 076562",
        "Quiero cancelarla",
        "No",
    ):
        transcript.append(service._process(body, "600111222", state, [])[0])

    assert "fecha" in transcript[0].casefold()
    assert "La terraza" in transcript[4]
    assert "Código de reserva" in transcript[6]
    assert "Qué quieres cambiar" in transcript[7]
    assert transcript[8] == "Abrimos hasta las 23:00."
    assert "10 personas" in transcript[9]
    assert "cambia la reserva" in transcript[10]
    assert "Juanfran" in transcript[12] and "Juanfran" in transcript[13]
    assert "fecha" in transcript[14].casefold()
    assert "Qué quieres cambiar" in transcript[15]
    assert "cancelar" in transcript[16].casefold()
    assert reservations.modify_calls == []
    assert reservations.cancel_calls == []


def test_modificacion_identica_no_genera_propuesta(monkeypatch):
    reservations = FakeReservations([_reservation(1, "076562")])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("modify", people=2, reservation_code="076562"),
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}

    response, _ = service._process("Quiero modificarla para 2 personas", "600111222", state, [])

    assert "datos actuales" in response
    assert state["mode"] == "collect_modify"
    assert "proposal" not in state


def test_propuesta_expirada_no_olvida_la_reserva_ni_muta():
    reservations = FakeReservations([_reservation(1, "767436")])
    service = WhatsAppChatbotService(reservations)
    state = {}
    service._remember_selected(state, reservations.reservations[0])
    state.update({
        "mode": "confirm_cancel",
        "proposal": {"operation": "cancel", "reservation_id": 1},
        "proposal_expires_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),
    })

    response = service._confirm_pending(state, "600111222")

    assert "caducado" in response
    assert state["selected_reservation"]["id"] == 1
    assert reservations.cancel_calls == []


def test_referencia_natural_nueva_prevalece_sobre_la_seleccion_anterior(monkeypatch):
    first = _reservation(1, "111111")
    first.update({"fecha": "2026-09-02", "hora": "21:00"})
    second = _reservation(2, "222222")
    second.update({"fecha": "2026-09-02", "hora": "23:00"})
    reservations = FakeReservations([first, second])
    service = WhatsAppChatbotService(reservations)
    state = {}
    service._remember_selected(state, first)
    monkeypatch.setattr(chatbot_selection, "datetime", SimpleNamespace(
        now=lambda *_args, **_kwargs: datetime(2026, 9, 2, tzinfo=timezone.utc)
    ))

    selected = service._resolve_reservation(reservations.reservations, None, state, "la de hoy a las 23")

    assert selected["id"] == 2


def test_datos_nuevos_no_cambian_la_reserva_seleccionada_durante_modificacion(monkeypatch):
    original = _reservation(1, "570471")
    original.update({"fecha": "2026-09-03", "hora": "23:00", "personas": 4, "ubicacion_id": "1"})
    other = _reservation(2, "222222")
    other.update({"fecha": "2026-09-04", "hora": "14:30", "personas": 9, "ubicacion_id": "1"})
    interpretations = iter([
        _interpretation("modify"),
        _interpretation(
            "unknown",
            date="2026-09-04",
            location="Comedor Interior",
            reservation_reference={
                "code": None,
                "date": "2026-09-04",
                "time": None,
                "ordinal": None,
                "selected": False,
            },
        ),
    ])
    service = WhatsAppChatbotService(
        FakeReservations([original, other]), interpreter=lambda *_: next(interpretations)
    )
    state = {}
    service._remember_selected(state, original)
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.normalizar_ubicacion",
        lambda value: {"id": "2", "nombre": "Comedor Interior"} if "interior" in str(value).casefold() else {"id": "1", "nombre": "Terraza"},
    )

    service._process("Quiero modificar la reserva", "600111222", state, [])
    response, _ = service._process(
        "La fecha, cámbiala para mañana, y la ubicación al comedor interior",
        "600111222",
        state,
        [],
    )

    assert state["proposal"]["reservation_id"] == 1
    assert state["proposal"]["hora"] == "23:00"
    assert state["proposal"]["personas"] == 4
    assert "14:30" not in response
    assert "9 personas" not in response


def test_hora_canonica_recupera_un_slot_antiguo_corrupto(monkeypatch):
    reservation = _reservation(1, "570471")
    reservation.update({"fecha": "2026-09-04", "hora": "14:30", "personas": 4})
    service = WhatsAppChatbotService(
        FakeReservations([reservation]),
        interpreter=lambda *_: _interpretation("unknown"),
    )
    state = {
        "mode": "collect_modify",
        "reservation_id": 1,
        "reservation_version": reservation["actualizado_en"].isoformat(),
        "changes": {"hora": "23:00:valor-corrupto"},
    }
    service._remember_selected(state, reservation)
    state.update({"mode": "collect_modify", "changes": {"hora": "23:00:valor-corrupto"}})
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )

    response, _ = service._process("23:00", "600111222", state, [])

    assert "formato de hora" not in response.casefold()
    assert state["proposal"]["hora"] == "23:00"


def test_numero_ambiguo_no_se_convierte_en_hora_y_personas(monkeypatch):
    interpretations = iter([
        _interpretation("create", date="2026-09-05"),
        _interpretation("create", time="14:00", people=2, ambiguous_fields=["time", "people"]),
    ])
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: next(interpretations))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    state = {}

    service._process("Quiero reservar el sábado", "600111222", state, [])
    response, _ = service._process("2", "600111222", state, [])

    assert "hora" in response.casefold()
    assert "hora" not in state["data"]
    assert "personas" not in state["data"]
    assert reservations.create_calls == []


def test_timeout_del_modelo_degrada_sin_mutaciones(monkeypatch):
    generate = MagicMock(side_effect=TimeoutError("deadline"))
    monkeypatch.setattr(
        chatbot_module,
        "_vertex_client",
        SimpleNamespace(models=SimpleNamespace(generate_content=generate)),
    )
    reservations = FakeReservations()
    service = WhatsAppChatbotService(reservations)

    result = service._interpret_with_vertex("Gestiona mi reserva", {}, [])

    assert result["intent"] == "unknown"
    assert generate.call_count == 1
    assert reservations.create_calls == []
    assert reservations.modify_calls == []
    assert reservations.cancel_calls == []


def test_interpretacion_confirm_sin_propuesta_no_muta():
    reservations = FakeReservations()
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("confirm"),
    )

    response, intent = service._process("Hazlo", "600111222", {}, [])

    assert intent == "unknown"
    assert "Qué necesitas" in response
    assert reservations.create_calls == []
    assert reservations.modify_calls == []
    assert reservations.cancel_calls == []


def test_dos_mensajes_simultaneos_se_serializan_y_deduplican(db_session):
    def slow_interpreter(body, *_args):
        time.sleep(0.05)
        return _interpretation("faq", answer=f"Respuesta: {body}")

    service = WhatsAppChatbotService(FakeReservations(), interpreter=slow_interpreter)
    kwargs = dict(phone="whatsapp:+34600111222", body="¿Qué horario tenéis?", message_sid="SM-simultaneo")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _index: service.process_message(**kwargs), range(2)))

    assert sorted(result["duplicate"] for result in results) == [False, True]


def test_pausa_normal_de_whatsapp_no_descarta_el_flujo(monkeypatch):
    assert chatbot_module.SESSION_TTL > timedelta(minutes=30)
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation("unknown", time="22:30"),
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {"mode": "collect_create", "data": {"fecha": "2026-09-05"}}

    response, intent = service._process("A las 22:30", "600111222", state, [])

    assert intent == "create"
    assert "personas" in response.casefold()
    assert state["data"]["fecha"] == "2026-09-05"
    assert state["data"]["hora"] == "22:30"


def test_export_real_4_am_no_prepara_cambio_a_16():
    reservation = _reservation(1, "993734")
    reservation.update({"hora": "16:08", "personas": 10})
    reservations = FakeReservations([reservation])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: _interpretation(
            "modify", reservation_code="993734", time="04:00", time_meridiem="am"
        ),
    )
    state = {}

    response, _ = service._process(
        "993734, quiero cambiar la hora a las 4 am", "600111222", state, []
    )

    assert "16:00" not in response
    assert "¿Confirmas?" not in response
    assert "proposal" not in state


def test_referencia_alucinada_sin_anclaje_se_descarta():
    reference = WhatsAppChatbotService._validated_reference(
        "Quiero cambiarla a las 4 am",
        {"code": None, "date": None, "time": "23:00", "ordinal": None, "selected": False},
    )

    assert reference["time"] is None


def test_rechazar_la_creacion_descarta_la_propuesta(monkeypatch):
    service = WhatsAppChatbotService(
        FakeReservations([]),
        interpreter=lambda *_: _interpretation(
            "create", name="Ana", date="2026-09-05", time="22:00", people=2, location="Terraza"
        ),
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}
    service._process("Quiero reservar", "600111222", state, [])

    response, intent = service._process("No", "600111222", state, [], _interpretation("reject"))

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
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    state = {}
    service._process("Quiero reservar", "600111222", state, [])

    response, _ = service._process("Sí", "600111222", state, [], _interpretation("confirm"))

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
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time: (True, time),
    )
    state = {}

    proposal, _ = service._process("Cámbiala al sábado a las diez para cuatro en terraza", "600111222", state, [])

    assert "¿Confirmas?" in proposal
    assert state["mode"] == "confirm_modify"
    assert reservations.modify_calls == []

    confirmed, intent = service._process("Sí", "600111222", state, [], _interpretation("confirm"))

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

    response, _ = service._process("confirmo", "600111222", state, [], _interpretation("confirm"))

    assert "cancelada correctamente" in response
    args, kwargs = reservations.cancel_calls[0]
    assert args == (1,)
    assert kwargs["origen"] == "whatsapp"
    assert kwargs["version_esperada"] == "2026-08-30T10:00:00+00:00"
    assert kwargs["operation_key"]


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
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time: (True, time),
    )
    state = {}
    service._process("Cámbiala a las diez", "600111222", state, [])

    response, intent = service._process("No", "600111222", state, [], _interpretation("reject"))

    assert intent == "reject"
    assert "no haré ningún cambio" in response
    assert reservations.modify_calls == []
    assert "mode" not in state
    assert state["selected_reservation"]["id"] == 1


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
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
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


def test_reserva_sigue_vigente_durante_su_duracion():
    repository = object.__new__(PostgresRepository)
    repository._timezone = timezone.utc
    ongoing = SimpleNamespace(fin=datetime.now(timezone.utc) + timedelta(minutes=30))
    expired = SimpleNamespace(fin=datetime.now(timezone.utc) - timedelta(seconds=1))

    assert repository._es_reserva_vigente(ongoing)
    assert not repository._es_reserva_vigente(expired)


def test_comprobante_whatsapp_vincula_la_reserva_y_descarta_propuestas(db_session):
    store = WhatsAppSessionStore()
    now = datetime.now(timezone.utc)
    store.ensure("600111222", now)
    chat = db_session.query(WhatsAppChatSession).filter_by(
        restaurant_id=chatbot_module.Config.RESTAURANT_ID,
        phone_normalized="600111222",
    ).one()
    chat.state = {
        "mode": "confirm_cancel",
        "proposal": {"operation": "cancel", "reservation_id": 99},
        "_turn_index": 3,
    }
    db_session.commit()

    assert store.remember_notified_reservation(
        phone="whatsapp:+34600111222",
        reservation_id=7,
        code="570471",
        version=now,
        now=now,
    )

    db_session.expire_all()
    chat = db_session.query(WhatsAppChatSession).filter_by(
        restaurant_id=chatbot_module.Config.RESTAURANT_ID,
        phone_normalized="600111222",
    ).one()
    assert chat.state["selected_reservation"]["id"] == 7
    assert chat.state["selected_reservation"]["code"] == "570471"
    assert chat.state["_turn_index"] == 3
    assert "proposal" not in chat.state
    assert "mode" not in chat.state
    assert chat.history == []


def test_comprobante_fija_el_objetivo_ante_referencias_alucinadas(monkeypatch):
    notified = _reservation(1, "574436")
    notified.update({"fecha": "2026-09-04", "hora": "13:00", "personas": 6, "ubicacion_id": "2"})
    other = _reservation(2, "999999")
    other.update({"fecha": "2026-09-05", "hora": "14:30", "personas": 7, "ubicacion_id": "1"})
    service = WhatsAppChatbotService(FakeReservations([notified, other]))
    state = {}
    service._remember_selected(state, notified, source="last_notification")
    state["notified_at"] = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )

    response, _ = service._process(
        "Quiero modificar la reserva para las 14:30", "600111222", state, [],
        _interpretation("modify", time="14:30", reservation_reference={"ordinal": 2, "time": "14:30"}),
    )

    assert state["proposal"]["reservation_id"] == 1
    assert "574436" in response
    assert "6 personas" in response
    assert "7 personas" not in response


def test_ultima_reserva_usa_el_orden_reciente_y_no_el_modelo():
    latest = _reservation(2, "999999")
    service = WhatsAppChatbotService(FakeReservations([latest, _reservation(1, "574436")]))

    selected = service._resolve_reservation(service.reservations.reservations, None, {}, "Quiero modificar la última reserva")

    assert selected["id"] == 2


def test_elegir_campo_pide_el_valor_y_no_repite_la_pregunta(monkeypatch):
    reservation = _reservation(1, "574436")
    service = WhatsAppChatbotService(FakeReservations([reservation]))
    state = {"mode": "collect_modify", "reservation_id": 1, "reservation_version": reservation["actualizado_en"].isoformat()}
    service._remember_selected(state, reservation, source="single_active")
    state["mode"] = "collect_modify"
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )

    prompt, _ = service._process("La fecha", "600111222", state, [], _interpretation("unknown"))
    proposal, _ = service._process("2026-09-05", "600111222", state, [], _interpretation("unknown", date="2026-09-05"))

    assert "nueva fecha" in prompt.casefold()
    assert state["proposal"]["reservation_id"] == 1
    assert state["proposal"]["fecha"] == "2026-09-05"
    assert "¿confirmas?" in proposal.casefold()


def test_preguntas_durante_propuesta_responden_sin_perder_el_objetivo(monkeypatch):
    reservation = _reservation(1, "574436")
    service = WhatsAppChatbotService(FakeReservations([reservation]))
    state = {}
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    service._process("Cámbiala a las 22:00", "600111222", state, [], _interpretation("modify", time="22:00"))

    about, _ = service._process("¿De qué reserva me estás hablando?", "600111222", state, [], _interpretation("unknown"))
    count, _ = service._process("¿Cuántas reservas tengo activas?", "600111222", state, [], _interpretation("unknown"))

    assert "574436" in about
    assert "una reserva activa" in count.casefold()
    assert state["proposal"]["reservation_id"] == 1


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
    assert second == {"response": first["response"], "duplicate": True}


def test_reintento_del_messagesid_no_duplica_una_creacion(db_session, monkeypatch):
    now = datetime.now(timezone.utc)
    future_saturday = (now + timedelta(days=(5 - now.weekday()) % 7 or 7)).date().isoformat()
    reservations = FakeReservations([])
    interpretations = iter([
        _interpretation("create", name="Ana", date=future_saturday, time="22:00", people=2, location="Terraza"),
        _interpretation("confirm"),
    ])
    service = WhatsAppChatbotService(
        reservations,
        interpreter=lambda *_: next(interpretations),
    )
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live", lambda date: (True, date))
    monkeypatch.setattr("alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live", lambda date, time: (True, time))
    proposed = service.process_message(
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

    assert len(reservations.create_calls) == 1, (proposed, first)
    assert first["duplicate"] is False
    assert duplicate == {"response": first["response"], "duplicate": True}


def _prepare_agent_create(service, state, monkeypatch):
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda date: (True, date),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    state["_turn_index"] = 1
    return service._tool_prepare_create(state, {
        "nombre": "Ana", "fecha": "2026-09-05", "hora": "22:00",
        "personas": 2, "ubicacion": "Terraza",
    }, "Reserva para Ana mañana a las 22:00 en terraza")


def test_agente_prepara_sin_escribir_y_exige_turno_posterior(monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {}

    result = _prepare_agent_create(service, state, monkeypatch)

    assert result["propuesta"]["operation"] == "create"
    assert reservations.create_calls == []
    same_turn = service._tool_confirm("600111222", state)
    assert same_turn["estado"] == "propuesta_no_presentada"
    assert reservations.create_calls == []


def test_agente_correccion_de_ubicacion_bloquea_confirmacion_del_mismo_turno(monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {}
    _prepare_agent_create(service, state, monkeypatch)
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.normalizar_ubicacion",
        lambda value: {"id": "3", "nombre": "Comedor Exterior"}
        if str(value).casefold() == "comedor exterior"
        else {"id": "2", "nombre": "Terraza"},
    )
    agent = WhatsAppConversationAgent(service)
    turn = {"changed_proposal": False}

    corrected = agent._execute(
        "preparar_reserva", {"ubicacion": "Comedor Exterior"},
        "Sí, pero mejor en comedor exterior", "600111222", state, turn,
    )
    blocked = agent._execute(
        "confirmar_propuesta", {}, "Sí, pero mejor en comedor exterior",
        "600111222", state, turn,
    )

    assert corrected["propuesta"]["ubicacion"] == "Comedor Exterior"
    assert blocked["estado"] == "confirmacion_no_autorizada"
    assert reservations.create_calls == []


def test_agente_confirma_en_turno_posterior_y_conserva_operacion_determinista(monkeypatch):
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {}
    _prepare_agent_create(service, state, monkeypatch)
    state["_turn_index"] = 2

    result = WhatsAppConversationAgent(service)._execute(
        "confirmar_propuesta", {}, "Vale, adelante", "600111222", state,
        {"changed_proposal": False},
    )

    assert "confirmada" in result["respuesta"].casefold()
    assert len(reservations.create_calls) == 1
    assert state == {}


def test_agente_responde_al_saludo_sin_vertex():
    client = SimpleNamespace(models=SimpleNamespace(generate_content=MagicMock()))
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    agent = WhatsAppConversationAgent(service, client=client)

    response, intent = agent.run(
        body="Hola", phone="600111222", state={}, history=[]
    )

    assert response == "¡Hola! ¿En qué puedo ayudarte?"
    assert intent == "greeting"
    client.models.generate_content.assert_not_called()


def test_listado_del_agente_incluye_nombre_y_acota_listas_largas():
    items = []
    for index in range(12):
        reservation = _reservation(index + 1, f"{index + 1:06d}")
        reservation["nombre"] = f"Titular {index + 1}"
        items.append(reservation)
    service = WhatsAppChatbotService(
        FakeReservations(items), interpreter=lambda *_: _interpretation("unknown")
    )

    result = service._tool_list_owned("600111222")

    assert result["total"] == 12
    assert result["mostradas"] == 10
    assert result["hay_mas"] is True
    assert result["items"][0]["nombre"] == "Titular 1"
    assert result["items"][-1]["codigo"] == "000010"


def test_nueva_intencion_reemplaza_propuesta_de_cancelacion(monkeypatch):
    reservation = _reservation(1, "574436")
    service = WhatsAppChatbotService(
        FakeReservations([reservation]), interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 1}
    service._remember_selected(state, reservation, source="tool_list")
    service._tool_prepare_cancel("600111222", state)
    state["_turn_index"] = 2
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )

    result = WhatsAppConversationAgent(service)._execute(
        "preparar_modificacion", {"fecha": "2026-09-05"},
        "No, la voy a cambiar para el sábado", "600111222", state,
        {"changed_proposal": False},
    )

    assert result["propuesta"]["operation"] == "modify"
    assert result["propuesta"]["fecha"] == "2026-09-05"
    assert state["selected_reservation"]["code"] == "574436"
    assert service.reservations.cancel_calls == []
    assert service.reservations.modify_calls == []


def test_fallo_de_tool_revierte_sus_cambios_y_permite_continuar(monkeypatch):
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 3, "dato_seguro": "conservar"}
    turn = {"changed_proposal": False}

    def broken_tool(current_state, _args, _body):
        current_state["dato_seguro"] = "corrupto"
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(service, "_tool_prepare_create", broken_tool)
    result = WhatsAppConversationAgent(service)._execute_safely(
        "preparar_reserva", {"personas": 2}, "Para dos", "600111222", state, turn
    )

    assert result["estado"] == "tool_error"
    assert result["herramienta"] == "preparar_reserva"
    assert state == {"_turn_index": 3, "dato_seguro": "conservar"}
    assert turn == {"changed_proposal": False}


def test_timeout_del_agente_no_deja_el_turno_atascado():
    generate = MagicMock(side_effect=[
        TimeoutError("vertex lento"),
        SimpleNamespace(function_calls=[], text="¿Qué dato quieres cambiar?"),
    ])
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 4, "dato_seguro": "conservar"}

    response, intent = WhatsAppConversationAgent(service, client=client).run(
        body="Quiero cambiar mi reserva", phone="600111222", state=state, history=[]
    )

    assert intent == "agent_timeout"
    assert "volver a intentarlo" in response.casefold()
    assert state == {"_turn_index": 4, "dato_seguro": "conservar"}

    recovered, recovered_intent = WhatsAppConversationAgent(service, client=client).run(
        body="Quiero cambiar la fecha", phone="600111222", state=state, history=[]
    )

    assert recovered == "¿Qué dato quieres cambiar?"
    assert recovered_intent == "conversation"
    assert generate.call_count == 2


def test_504_de_vertex_se_reintenta_una_vez_y_se_recupera():
    class VertexDeadlineError(Exception):
        status_code = 504

    generate = MagicMock(side_effect=[
        VertexDeadlineError("deadline exceeded"),
        SimpleNamespace(function_calls=[], text="¿A nombre de quién hago la reserva?"),
    ])
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )

    response, intent = WhatsAppConversationAgent(service, client=client).run(
        body="Quiero reservar", phone="600111222", state={}, history=[], message_sid="SM-retry-504"
    )

    assert response == "¿A nombre de quién hago la reserva?"
    assert intent == "conversation"
    assert generate.call_count == 2


def test_504_de_vertex_se_clasifica_como_timeout():
    class VertexDeadlineError(Exception):
        status_code = 504

    generate = MagicMock(side_effect=[
        VertexDeadlineError("deadline exceeded"),
        VertexDeadlineError("deadline exceeded"),
    ])
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    agent = WhatsAppConversationAgent(service, client=client)
    response, intent = agent.run(
        body="Quiero reservar", phone="600111222", state={}, history=[], message_sid="SM-timeout-504"
    )

    assert intent == "agent_timeout"
    assert "tardando demasiado" in response.casefold()
    # Tras el único reintento permitido, un segundo 504 sigue siendo timeout,
    # no un error genérico.
    assert generate.call_count == 2


def test_cliente_vertex_cerrado_se_recrea_y_reintenta_una_vez(monkeypatch):
    closed_generate = MagicMock(
        side_effect=RuntimeError("Cannot send a request, as the client has been closed.")
    )
    recovered_generate = MagicMock(
        return_value=SimpleNamespace(function_calls=[], text="¿Qué reserva quieres cancelar?")
    )
    clients = iter((
        SimpleNamespace(models=SimpleNamespace(generate_content=closed_generate)),
        SimpleNamespace(models=SimpleNamespace(generate_content=recovered_generate)),
    ))
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.agent.genai.Client", lambda **_kwargs: next(clients)
    )
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    agent = WhatsAppConversationAgent(service)

    response, intent = agent.run(
        body="Quiero cancelar una reserva", phone="600111222", state={}, history=[]
    )

    assert response == "¿Qué reserva quieres cancelar?"
    assert intent == "conversation"
    assert closed_generate.call_count == 1
    assert recovered_generate.call_count == 1


def test_cliente_vertex_efimero_permanece_vivo_hasta_enviar_la_peticion(monkeypatch):
    import weakref

    result = SimpleNamespace(function_calls=[], text="Listo")

    class Models:
        def __init__(self, client):
            self._client = weakref.ref(client)

        def generate_content(self, **_kwargs):
            client = self._client()
            if client is None or client.closed:
                raise RuntimeError("Cannot send a request, as the client has been closed.")
            return result

    class EphemeralClient:
        def __init__(self):
            self.closed = False
            self.models = Models(self)

        def __del__(self):
            self.closed = True

    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.agent.genai.Client", lambda **_kwargs: EphemeralClient()
    )
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    agent = WhatsAppConversationAgent(service)

    response, recovered = agent._generate_with_recovery(
        contents=[], started=time.monotonic() - 1, message_sid="SM-ephemeral-client"
    )

    assert response is result
    assert recovered is False


def test_agente_fija_la_ultima_reserva_aunque_hubiera_otra_seleccionada():
    latest = _reservation(2, "393388")
    latest["nombre"] = "Maripaz"
    previous = _reservation(1, "574436")
    reservations = FakeReservations([latest, previous])
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 2}
    service._remember_selected(state, previous, source="pinned_flow")
    client = SimpleNamespace(models=SimpleNamespace(generate_content=MagicMock(
        return_value=SimpleNamespace(function_calls=[], text="Voy a cancelar la más reciente.")
    )))

    response, intent = WhatsAppConversationAgent(service, client=client).run(
        body="La última", phone="600111222", state=state,
        history=[{"role": "user", "content": "Quiero cancelarla"}],
    )

    assert response == "Voy a cancelar la más reciente."
    assert intent == "conversation"
    assert state["selected_reservation"]["code"] == "393388"
    assert state["selection_source"] == "most_recent"


def test_limite_de_rondas_se_registra_y_restaura_el_estado():
    call = SimpleNamespace(name="listar_reservas_activas", args={})
    model_content = SimpleNamespace(role="model", parts=[])
    repeated = SimpleNamespace(
        function_calls=[call], candidates=[SimpleNamespace(content=model_content)]
    )
    generate = MagicMock(return_value=repeated)
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    service = WhatsAppChatbotService(
        FakeReservations([]), interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 5, "dato_seguro": "conservar"}

    _response, intent = WhatsAppConversationAgent(service, client=client).run(
        body="Consulta mis reservas", phone="600111222", state=state, history=[]
    )

    assert intent == "tool_limit"
    assert generate.call_count == WhatsAppConversationAgent.MAX_TOOL_ROUNDS
    assert state == {"_turn_index": 5, "dato_seguro": "conservar"}


def test_truncado_de_respuesta_no_corta_el_ultimo_elemento():
    response = ("Reserva 123456 a nombre de Ana.\n" * 80).strip()

    truncated = _truncate_response(response)

    assert len(truncated) <= chatbot_contracts.MAX_RESPONSE_LENGTH
    assert truncated.endswith("…")
    assert truncated.splitlines()[-2].endswith("Ana.")


def _allow_live_availability(monkeypatch):
    monkeypatch.setattr(
        "alchify.voice.live.tools._validar_fecha",
        lambda date: (True, date),
    )
    monkeypatch.setattr(
        "alchify.voice.live.tools._validar_fecha_y_hora",
        lambda date, time: (True, time),
    )
    monkeypatch.setattr(
        "alchify.voice.live.tools.normalizar_ubicacion",
        lambda location: {"id": "2", "nombre": "Terraza"}
        if str(location).casefold() == "terraza" else None,
    )


def test_disponibilidad_whatsapp_con_todos_los_datos_usa_motor_live(monkeypatch):
    _allow_live_availability(monkeypatch)
    reservations = FakeReservations([], available=True)
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )

    result = service._tool_check_availability({
        "fecha": "2099-01-01", "hora": "14:00",
        "personas": 4, "ubicacion": "Terraza",
    })

    assert result == {"estado": "disponible", "disponible": True}
    assert len(reservations.availability_calls) == 1
    assert reservations.availability_calls[0][1]["ubicacion_id"] == "2"


def _enable_requests(monkeypatch):
    from alchify.config import Config
    monkeypatch.setattr(Config, "DATABASE_URL", "")
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", True)


def test_whatsapp_solicitud_no_expone_disponibilidad_ni_consulta_mesas(monkeypatch):
    _allow_live_availability(monkeypatch)
    _enable_requests(monkeypatch)
    reservations = FakeReservations([], available=False)
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {"_turn_index": 1}

    result = WhatsAppConversationAgent(service)._execute(
        "comprobar_disponibilidad",
        {"fecha": "2099-01-01", "hora": "14:30", "personas": 6, "ubicacion": "Terraza"},
        "¿Hay sitio para seis a las 14:30 en terraza?", "600111222", state,
        {"changed_proposal": False},
    )

    assert result == {"estado": "solicitud_admisible", "requiere_confirmacion_restaurante": True}
    assert reservations.availability_calls == reservations.create_calls == []
    assert state["availability_query"]["estado"] == "solicitud_admisible"
    assert "proposal" not in state


def test_completar_consulta_manual_no_expone_disponible_en_resultado_anidado(monkeypatch):
    _allow_live_availability(monkeypatch)
    _enable_requests(monkeypatch)
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {"_turn_index": 2}
    service._tool_check_availability({"fecha": "2099-01-01", "hora": "14:30"}, state)

    result = service._tool_prepare_create(state, {"personas": 6, "ubicacion": "Terraza"}, "6 en terraza")

    assert result["resultado"] == {"estado": "solicitud_admisible", "requiere_confirmacion_restaurante": True}
    assert reservations.availability_calls == reservations.create_calls == []


def test_prompt_whatsapp_conserva_regla_de_solicitudes_con_contexto_largo(monkeypatch):
    from alchify.core.prompts import reservation_request_rule
    from alchify.whatsapp_chatbot import agent as agent_module
    _enable_requests(monkeypatch)
    rule = reservation_request_rule("whatsapp")
    monkeypatch.setattr(agent_module, "crear_system_prompt", lambda **_: "x" * chatbot_contracts.MAX_CONTEXT_CHARS + rule)
    service = WhatsAppChatbotService(FakeReservations([]), interpreter=lambda *_: _interpretation("unknown"))

    instruction = WhatsAppConversationAgent(service)._instruction("Quiero reservar", {}, [])

    assert instruction.count(rule) == 1
    assert "disponibilidad comprobada o solicitud pendiente de revisión" in instruction


def test_propuesta_whatsapp_manual_pide_confirmar_solicitud_sin_prometer_mesa(monkeypatch):
    _enable_requests(monkeypatch)
    reservations = FakeReservations([], available=False)
    service = WhatsAppChatbotService(reservations, interpreter=lambda *_: _interpretation("unknown"))
    state = {}

    result = _prepare_agent_create(service, state, monkeypatch)
    repeated = service._pending_proposal_summary(state)

    for response in (result["respuesta"], repeated):
        assert "solicitud" in response
        assert "todavía no está confirmada" in response
        assert "¿Confirmas los datos para enviarla?" in response
    assert state["proposal"]["operation"] == "create"
    assert reservations.availability_calls == reservations.create_calls == []


def test_disponibilidad_whatsapp_con_datos_faltantes_no_consulta_mesas(monkeypatch):
    _allow_live_availability(monkeypatch)
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )

    result = service._tool_check_availability({
        "fecha": "2099-01-01", "hora": "14:00",
    })

    assert result["estado"] == "datos_incompletos"
    assert "el número de comensales" in result["datos_faltantes"]
    assert any("ubicación" in item for item in result["datos_faltantes"])
    assert reservations.availability_calls == []


def test_consulta_disponibilidad_no_crea_propuesta(monkeypatch):
    _allow_live_availability(monkeypatch)
    reservations = FakeReservations([], available=True)
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 1}

    result = WhatsAppConversationAgent(service)._execute(
        "comprobar_disponibilidad",
        {"fecha": "2099-01-01", "hora": "14:00", "personas": 4, "ubicacion": "Terraza"},
        "¿Hay sitio mañana a las 14:00 para 4 en terraza?",
        "600111222", state, {"changed_proposal": False},
    )

    assert result["disponible"] is True
    assert state["availability_query"] == {
        "datos": {
            "fecha": "2099-01-01", "hora": "14:00",
            "personas": 4, "ubicacion": "Terraza",
        },
        "estado": "disponible",
        "datos_faltantes": [],
    }
    assert reservations.create_calls == []
    assert "proposal" not in state


def test_consulta_seguida_de_peticion_explicita_continua_reserva(monkeypatch):
    _allow_live_availability(monkeypatch)
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda date: (True, date),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.normalizar_ubicacion",
        lambda location: {"id": "2", "nombre": "Terraza"},
    )
    availability_call = SimpleNamespace(name="comprobar_disponibilidad", args={
        "fecha": "2099-01-01", "hora": "14:00", "personas": 4, "ubicacion": "Terraza",
    })
    create_call = SimpleNamespace(name="preparar_reserva", args={
        "fecha": "2099-01-01", "hora": "14:00", "personas": 4, "ubicacion": "Terraza",
    })
    responses = [
        SimpleNamespace(function_calls=[availability_call], candidates=[SimpleNamespace(content=SimpleNamespace())]),
        SimpleNamespace(function_calls=[], text="Sí, hay sitio."),
        SimpleNamespace(function_calls=[create_call], candidates=[SimpleNamespace(content=SimpleNamespace())]),
        SimpleNamespace(function_calls=[], text="Perfecto. ¿A nombre de quién?"),
    ]
    client = SimpleNamespace(models=SimpleNamespace(generate_content=MagicMock(side_effect=responses)))
    reservations = FakeReservations([], available=True)
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    agent = WhatsAppConversationAgent(service, client=client)
    state = {"_turn_index": 1}

    availability_response, _ = agent.run(
        body="¿Hay sitio el 1 de enero de 2099 a las 14:00 para 4 en terraza?",
        phone="600111222", state=state, history=[],
    )
    assert availability_response == "Sí, hay sitio."
    assert "proposal" not in state

    state["_turn_index"] = 2
    reserve_response, _ = agent.run(
        body="Vale, quiero reservar", phone="600111222", state=state,
        history=[
            {"role": "user", "content": "¿Hay sitio el 1 de enero de 2099 a las 14:00 para 4 en terraza?"},
            {"role": "assistant", "content": availability_response},
        ],
    )

    assert "nombre" in reserve_response.casefold()
    assert state["data"] == {
        "fecha": "2099-01-01", "hora": "14:00", "personas": 4, "ubicacion": "Terraza",
    }
    assert "proposal" not in state
    assert reservations.create_calls == []


def test_disponibilidad_no_asume_ubicacion(monkeypatch):
    _allow_live_availability(monkeypatch)
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )

    result = service._tool_check_availability({
        "fecha": "2099-01-01", "hora": "14:00", "personas": 4,
    })
    declaration = next(
        item for item in WhatsAppConversationAgent._declarations()[0].function_declarations
        if item.name == "comprobar_disponibilidad"
    )

    assert result["estado"] == "datos_incompletos"
    assert any("ubicación" in item for item in result["datos_faltantes"])
    assert "required" not in declaration.parameters_json_schema
    assert reservations.availability_calls == []


def test_contrato_disponibilidad_no_fuerza_a_inventar_personas():
    declaration = next(
        item for item in WhatsAppConversationAgent._declarations()[0].function_declarations
        if item.name == "comprobar_disponibilidad"
    )

    schema = declaration.parameters_json_schema
    assert set(schema["properties"]) == {"fecha", "hora", "personas", "ubicacion"}
    assert "required" not in schema
    assert "nunca estimarlo" in schema["properties"]["personas"]["description"]


def test_consulta_a_las_diez_sin_personas_pide_comensales_y_no_consulta(monkeypatch):
    _allow_live_availability(monkeypatch)
    call = SimpleNamespace(name="comprobar_disponibilidad", args={
        "fecha": "2099-01-01", "hora": "22:00",
    })
    responses = [
        SimpleNamespace(
            function_calls=[call],
            candidates=[SimpleNamespace(content=SimpleNamespace()),],
        ),
        SimpleNamespace(
            function_calls=[],
            text="¿Para cuántas personas y en qué zona quieres cenar?",
        ),
    ]
    client = SimpleNamespace(
        models=SimpleNamespace(generate_content=MagicMock(side_effect=responses))
    )
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 1}

    response, intent = WhatsAppConversationAgent(service, client=client).run(
        body="Hola, quiero saber si hay sitio para cenar hoy a las 10",
        phone="600111222", state=state, history=[],
    )

    assert intent == "conversation"
    assert "personas" in response.casefold()
    assert reservations.availability_calls == []
    assert "proposal" not in state
    assert "data" not in state


def test_preparar_reserva_sin_personas_no_inventa_valor_ni_propuesta(monkeypatch):
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda date: (True, date),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    reservations = FakeReservations([])
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 4}

    result = service._tool_prepare_create(state, {
        "nombre": "Harold", "fecha": "2099-01-01", "hora": "22:00",
        "ubicacion": "Comedor",
    }, "Harold")

    assert "personas" in result["respuesta"].casefold()
    assert state["data"].get("personas") is None
    assert "proposal" not in state
    assert reservations.availability_calls == []
    assert reservations.create_calls == []


def test_completar_consulta_comprueba_disponibilidad_antes_de_pedir_nombre(monkeypatch):
    _allow_live_availability(monkeypatch)
    reservations = FakeReservations([], available=True)
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 2}

    incomplete = service._tool_check_availability({
        "fecha": "2099-01-01", "hora": "20:30",
    }, state)
    result = service._tool_prepare_create(
        state,
        {"personas": 6, "ubicacion": "Terraza"},
        "6 en terraza",
    )

    assert incomplete["estado"] == "datos_incompletos"
    assert result == {
        "ok": True,
        "estado": "consulta_disponibilidad",
        "resultado": {"estado": "disponible", "disponible": True},
    }
    assert len(reservations.availability_calls) == 1
    args, kwargs = reservations.availability_calls[0]
    assert args[:3] == ("2099-01-01", "20:30", 6)
    assert kwargs["ubicacion_id"] == "2"
    assert state["availability_query"]["datos"]["personas"] == 6
    assert state["availability_query"]["datos"]["ubicacion"] == "Terraza"
    assert "proposal" not in state
    assert "data" not in state
    assert reservations.create_calls == []


def test_reserva_posterior_reutiliza_disponibilidad_y_entonces_pide_nombre(monkeypatch):
    _allow_live_availability(monkeypatch)
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_live",
        lambda date: (True, date),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.validar_fecha_hora_live",
        lambda date, time, **_kwargs: (True, time),
    )
    monkeypatch.setattr(
        "alchify.whatsapp_chatbot.reservation_flows.normalizar_ubicacion",
        lambda location: {"id": "2", "nombre": "Terraza"},
    )
    reservations = FakeReservations([], available=True)
    service = WhatsAppChatbotService(
        reservations, interpreter=lambda *_: _interpretation("unknown")
    )
    state = {"_turn_index": 3}
    service._tool_check_availability({
        "fecha": "2099-01-01", "hora": "21:30",
        "personas": 6, "ubicacion": "Terraza",
    }, state)

    result = service._tool_prepare_create(state, {}, "Vale, quiero reservar")

    assert "nombre" in result["respuesta"].casefold()
    assert state["data"] == {
        "fecha": "2099-01-01", "hora": "21:30",
        "personas": 6, "ubicacion": "Terraza",
    }
    assert "proposal" not in state
    assert reservations.create_calls == []


def test_rate_limit_whatsapp_usa_configuracion(monkeypatch):
    monkeypatch.setattr(chatbot_module.Config, "WHATSAPP_RATE_LIMIT", 2)
    monkeypatch.setattr(chatbot_module.Config, "WHATSAPP_RATE_WINDOW_MINUTES", 5)
    now = datetime.now(timezone.utc)
    chat = SimpleNamespace(rate_window_started_at=now, rate_message_count=0)

    assert WhatsAppSessionStore.consume_rate_limit(chat, now) is True
    assert WhatsAppSessionStore.consume_rate_limit(chat, now) is True
    assert WhatsAppSessionStore.consume_rate_limit(chat, now) is False

    chat.rate_window_started_at = now - timedelta(minutes=6)
    assert WhatsAppSessionStore.consume_rate_limit(chat, now) is True
    assert chat.rate_message_count == 1
