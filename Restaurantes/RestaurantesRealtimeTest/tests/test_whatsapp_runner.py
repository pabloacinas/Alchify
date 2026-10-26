import asyncio

from alchify_realtime_test.whatsapp_runner import WhatsAppConversation


class FakeChatbot:
    def __init__(self):
        self.calls = []

    def process_message(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "response": "¿Confirmas?", "duplicate": False, "intent": "create",
            "reservation_id": 12, "selection_source": "last_notification",
        }


def test_whatsapp_runner_uses_a_stable_phone_and_unique_message_sids():
    chatbot = FakeChatbot()
    conversation = WhatsAppConversation(session_number=7, service=chatbot)

    first, first_events = asyncio.run(conversation.send_turn("Hola"))
    second, second_events = asyncio.run(conversation.send_turn("Quiero reservar"))

    assert (first, second) == ("¿Confirmas?", "¿Confirmas?")
    assert [call["phone"] for call in chatbot.calls] == ["600123123", "600123123"]
    assert [event.message_sid for event in first_events + second_events] == ["RT-WA-0007-001", "RT-WA-0007-002"]
    assert first_events[0].reservation_id == 12
    assert first_events[0].selection_source == "last_notification"


def test_whatsapp_runner_records_a_malformed_service_result():
    conversation = WhatsAppConversation(session_number=1, service=type("Bot", (), {"process_message": lambda *_args, **_kwargs: "error"})())

    answer, events = asyncio.run(conversation.send_turn("Hola"))

    assert answer == ""
    assert events[0].response == "error"


def test_order_response_is_presented_locally_without_transport(monkeypatch):
    chatbot = type('Bot', (), {'process_message': lambda *_args, **_kwargs: dict(response='Comanda completa. ¿Confirmas?', queued_response=True, intent='pedido_propuesta')})()
    presented = []
    monkeypatch.setattr(WhatsAppConversation, '_presentar_respuesta_pedido', staticmethod(presented.append))
    answer, events = asyncio.run(WhatsAppConversation(session_number=2, service=chatbot).send_turn('Pedido'))
    assert answer == 'Comanda completa. ¿Confirmas?'
    assert presented == ['RT-WA-0002-001']
