"""Persistencia de sesiones de WhatsApp y control de concurrencia."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import WhatsAppChatSession
from .contracts import MAX_HISTORY_ITEMS, MAX_PROCESSED_SIDS, MAX_RESPONSE_LENGTH, REFERENCE_TTL, SESSION_TTL, _iso, _normalizar_telefono


class WhatsAppSessionStore:
    """Adaptador SQLAlchemy para el estado JSON persistido del chatbot."""

    def ensure(self, phone_normalized: str, now: datetime) -> None:
        with get_db_session() as session:
            session.execute(delete(WhatsAppChatSession).where(
                WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                WhatsAppChatSession.expires_at < now - timedelta(days=7),
            ))
            session.execute(insert(WhatsAppChatSession).values(
                restaurant_id=Config.RESTAURANT_ID,
                phone_normalized=phone_normalized,
                expires_at=now + SESSION_TTL,
            ).on_conflict_do_nothing(index_elements=["restaurant_id", "phone_normalized"]))

    def remember_notified_reservation(
        self,
        *,
        phone: str,
        reservation_id: int,
        code: str,
        version,
        now: datetime | None = None,
    ) -> bool:
        """Vincula un comprobante enviado con la siguiente conversación.

        Un comprobante es contexto conversacional, no sólo transporte. Al
        registrarlo se invalida cualquier propuesta anterior para impedir que
        un «sí» tardío opere sobre otra reserva.
        """
        phone_normalized = _normalizar_telefono(phone)
        if len(phone_normalized) != 9 or not reservation_id or not code:
            return False
        now = now or datetime.now(timezone.utc)
        with get_db_session() as session:
            session.execute(insert(WhatsAppChatSession).values(
                restaurant_id=Config.RESTAURANT_ID,
                phone_normalized=phone_normalized,
                expires_at=now + SESSION_TTL,
            ).on_conflict_do_nothing(index_elements=["restaurant_id", "phone_normalized"]))
            chat = self.lock(phone_normalized, session)
            previous = dict(chat.state or {})
            state = {
                "selected_reservation": {
                    "id": reservation_id,
                    "code": str(code),
                    "version": _iso(version),
                    "expires_at": (now + REFERENCE_TTL).isoformat(),
                },
                "reservation_id": reservation_id,
                "reservation_version": _iso(version),
                "notified_at": now.isoformat(),
            }
            if "_turn_index" in previous:
                state["_turn_index"] = previous["_turn_index"]
            chat.state = state
            # El comprobante abre una conversación sobre una reserva nueva.
            # No mezclar el historial de una gestión anterior con ese contexto.
            chat.history = []
            chat.last_response = ""
            chat.expires_at = now + SESSION_TTL
            chat.turn_revision += 1
            chat.updated_at = now
        return True

    def preflight(self, phone_normalized: str, message_sid: str, now: datetime) -> dict:
        """Deduplica y reserva el cupo antes de que se invoque al modelo."""
        with get_db_session() as session:
            chat = self.lock(phone_normalized, session)
            processed = list(chat.processed_message_sids or [])
            if message_sid and message_sid in processed:
                return {"duplicate": True, "response": chat.last_response or ""}
            return {
                "duplicate": False,
                "allowed": self.consume_rate_limit(chat, now),
                "state": dict(chat.state or {}),
                "history": list(chat.history or []),
                "expired": chat.expires_at <= now,
                "revision": chat.turn_revision,
            }

    def is_rate_limited(self, phone_normalized: str, now: datetime) -> bool:
        """Corta llamadas al modelo cuando el cupo ya se agotó."""
        with get_db_session() as session:
            chat = session.execute(select(WhatsAppChatSession).where(
                WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                WhatsAppChatSession.phone_normalized == phone_normalized,
            )).scalar_one()
            rate_window = timedelta(minutes=Config.WHATSAPP_RATE_WINDOW_MINUTES)
            return chat.rate_window_started_at > now - rate_window and chat.rate_message_count >= Config.WHATSAPP_RATE_LIMIT

    def snapshot(self, phone_normalized: str, message_sid: str, now: datetime) -> dict:
        """Lee el estado tras una colisión sin volver a consumir cupo."""
        with get_db_session() as session:
            chat = session.execute(select(WhatsAppChatSession).where(
                WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                WhatsAppChatSession.phone_normalized == phone_normalized,
            )).scalar_one()
            processed = list(chat.processed_message_sids or [])
            if message_sid and message_sid in processed:
                return {"duplicate": True, "response": chat.last_response or ""}
            return {
                "duplicate": False,
                "state": dict(chat.state or {}),
                "history": list(chat.history or []),
                "expired": chat.expires_at <= now,
                "revision": chat.turn_revision,
            }

    def lock(self, phone_normalized: str, session):
        return session.execute(select(WhatsAppChatSession).where(
            WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
            WhatsAppChatSession.phone_normalized == phone_normalized,
        ).with_for_update()).scalar_one()

    @staticmethod
    def consume_rate_limit(chat, now: datetime) -> bool:
        """Consume el cupo bajo bloqueo; nunca deja que el modelo lo evite."""
        rate_window = timedelta(minutes=Config.WHATSAPP_RATE_WINDOW_MINUTES)
        if chat.rate_window_started_at <= now - rate_window:
            chat.rate_window_started_at, chat.rate_message_count = now, 0
        chat.rate_message_count += 1
        return chat.rate_message_count <= Config.WHATSAPP_RATE_LIMIT

    def persist_limited(self, phone_normalized: str, body: str, message_sid: str, now: datetime) -> dict:
        response = "Has enviado demasiados mensajes seguidos. Inténtalo de nuevo más tarde."
        with get_db_session() as session:
            chat = self.lock(phone_normalized, session)
            processed = list(chat.processed_message_sids or [])
            if message_sid and message_sid in processed:
                return {"response": chat.last_response or "", "duplicate": True}
            if message_sid:
                processed.append(message_sid)
                chat.processed_message_sids = processed[-MAX_PROCESSED_SIDS:]
            history = list(chat.history or [])
            history.extend(({"role": "user", "content": body}, {"role": "assistant", "content": response}))
            chat.history = history[-MAX_HISTORY_ITEMS:]
            chat.last_response = response[:MAX_RESPONSE_LENGTH]
            chat.expires_at = now + SESSION_TTL
            chat.turn_revision += 1
            chat.updated_at = datetime.now(timezone.utc)
            return {"response": chat.last_response, "duplicate": False, "intent": "rate_limited"}
