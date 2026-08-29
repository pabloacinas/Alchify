import asyncio

from alchify_realtime_test.live_runner import LiveConversation


class FakeSession:
    def __init__(self):
        self.calls = 0

    async def receive(self):
        self.calls += 1
        if self.calls == 1:
            yield "tool"
        elif self.calls == 2:
            yield "answer"

    async def send_client_content(self, *, turns, turn_complete):
        self.sent_turn = turns
        self.turn_complete = turn_complete


class FakeLive:
    async def procesar_mensaje(self, session, message, **callbacks):
        if message == "tool":
            callbacks["on_tool_response"](
                type("Call", (), {"name": "comprobar_disponibilidad", "args": {"personas": 2}})(),
                type("Response", (), {"response": {"disponible": True}})(),
            )
        else:
            callbacks["on_output_transcription"]("Hay disponibilidad.", True)
            callbacks["on_turn_complete"]()


def test_receives_model_answer_after_tool_call():
    conversation = LiveConversation.__new__(LiveConversation)
    conversation._session = FakeSession()
    conversation.live = FakeLive()
    conversation.orchestrator = type("Orchestrator", (), {"registrar_turno_asistente": lambda _, text: None})()

    answer, tools = asyncio.run(conversation._receive_turn())

    assert answer == "Hay disponibilidad."
    assert tools[0].name == "comprobar_disponibilidad"
    assert conversation._session.calls == 2


def test_text_turn_uses_ordered_client_content():
    conversation = LiveConversation.__new__(LiveConversation)
    conversation._session = FakeSession()
    conversation.live = FakeLive()
    conversation.orchestrator = type("Orchestrator", (), {
        "registrar_turno_cliente": lambda _, text: None,
        "debe_retener_audio_proximo_turno": lambda _: False,
        "registrar_turno_asistente": lambda _, text: None,
    })()

    answer, _ = asyncio.run(conversation.send_turn("Hola"))

    assert answer == "Hay disponibilidad."
    assert conversation._session.turn_complete is True
    assert conversation._session.sent_turn.parts[0].text == "Hola"
