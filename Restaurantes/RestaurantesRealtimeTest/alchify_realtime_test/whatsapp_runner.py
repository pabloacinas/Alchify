"""Adaptador local para probar el chatbot de WhatsApp sin Twilio."""
from __future__ import annotations

import asyncio

from .models import WhatsAppEvent


class WhatsAppConversation:
    """Ejecuta el servicio real con una identidad y SIDs reproducibles."""

    def __init__(self, *, session_number: int, phone: str = "600123123", service=None):
        if service is None:
            from alchify.whatsapp_chatbot import WhatsAppChatbotService

            service = WhatsAppChatbotService()
        self.service = service
        self.phone = phone
        self.session_number = session_number
        self.turn_number = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    @staticmethod
    def _presentar_respuesta_pedido(message_sid):
        """El simulador presenta texto localmente; nunca llama al transporte Twilio."""
        from sqlalchemy import select
        from alchify.database.engine import get_db_session
        from alchify.database.models import MessageDelivery
        from alchify.pedidos.messaging import _presentada
        with get_db_session() as session:
            for delivery in session.scalars(select(MessageDelivery).where(
                MessageDelivery.payload['request_sid'].astext == message_sid,
                MessageDelivery.payload['kind'].astext == 'pedido_chat',
            ).order_by(MessageDelivery.id)):
                delivery.status = 'sent'
                _presentada(session, delivery)

    async def send_turn(self, text: str, *, message_sid: str | None = None) -> tuple[str, list[WhatsAppEvent]]:
        self.turn_number += 1
        sid = message_sid or f"RT-WA-{self.session_number:04d}-{self.turn_number:03d}"
        result = await asyncio.to_thread(
            self.service.process_message,
            phone=self.phone,
            body=text,
            message_sid=sid,
        )
        if not isinstance(result, dict):
            event = WhatsAppEvent(sid, None, False, result)
            return "", [event]
        if result.get('queued_response'):
            await asyncio.to_thread(self._presentar_respuesta_pedido, sid)
        response = result.get("response")
        event = WhatsAppEvent(
            message_sid=sid,
            intent=result.get("intent"),
            duplicate=bool(result.get("duplicate")),
            response=response,
            reservation_id=result.get("reservation_id") if isinstance(result.get("reservation_id"), int) else None,
            selection_source=result.get("selection_source") if isinstance(result.get("selection_source"), str) else None,
        )
        return response if isinstance(response, str) else "", [event]
