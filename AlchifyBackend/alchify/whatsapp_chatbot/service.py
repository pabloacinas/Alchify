"""Fachada pública del chatbot de WhatsApp."""
from __future__ import annotations
import logging
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import WhatsAppChatSession
from alchify.database.repository import PostgresRepository
from alchify.reservations.service import ServicioReservasReal
from .contracts import MAX_BODY_LENGTH, MAX_HISTORY_ITEMS, MAX_PROCESSED_SIDS, MAX_RESPONSE_LENGTH, RATE_LIMIT, RATE_WINDOW, SESSION_TTL, _normalizar_telefono
from .conversation import ConversationMixin
from .interpreter import InterpreterMixin
from .reservation_flows import ReservationFlowsMixin
from .selection import SelectionMixin
from .session_store import WhatsAppSessionStore
logger = logging.getLogger(__name__)

class WhatsAppChatbotService(ConversationMixin, ReservationFlowsMixin, SelectionMixin, InterpreterMixin):
    def __init__(self, reservation_service=None, interpreter=None, session_store=None):
        self._reservations = reservation_service or ServicioReservasReal()
        self._transactional_reservations = ContextVar(f"whatsapp_reservations_{id(self)}", default=None)
        self._interpreter = interpreter or self._interpret_with_vertex
        self._sessions = session_store or WhatsAppSessionStore()

    @property
    def reservations(self):
        return self._transactional_reservations.get() or self._reservations

    def process_message(self, *, phone: str, body: str, message_sid: str = "") -> dict:
        normalized_phone = _normalizar_telefono(phone)
        if len(normalized_phone) != 9:
            return {"response": "No he podido identificar tu número de teléfono.", "duplicate": False}
        body = str(body or "").strip()
        if not body:
            return {"response": "Escribe tu consulta para que pueda ayudarte.", "duplicate": False}
        if len(body) > MAX_BODY_LENGTH:
            return {"response": "El mensaje es demasiado largo. Resúmelo en menos de 1.000 caracteres.", "duplicate": False}

        now = datetime.now(timezone.utc)
        if self._sessions is not None:
            self._sessions.ensure(normalized_phone, now)
            if self._sessions.is_rate_limited(normalized_phone, now):
                return self._sessions.persist_limited(normalized_phone, body, message_sid, now)
        with get_db_session() as session:
            session.execute(delete(WhatsAppChatSession).where(
                WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                WhatsAppChatSession.expires_at < now - timedelta(days=7),
            ))
            session.execute(insert(WhatsAppChatSession).values(
                restaurant_id=Config.RESTAURANT_ID,
                phone_normalized=normalized_phone,
                expires_at=now + SESSION_TTL,
            ).on_conflict_do_nothing(index_elements=["restaurant_id", "phone_normalized"]))

        # Optimistic read -> network -> locked compare/apply. _process may call
        # reservation mutations, so it runs only after the revision check and
        # while this turn owns the row lock. Gemini never runs under that lock.
        for attempt in range(3):
            now = datetime.now(timezone.utc)
            with get_db_session() as session:
                chat = session.execute(select(WhatsAppChatSession).where(
                    WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                    WhatsAppChatSession.phone_normalized == normalized_phone,
                )).scalar_one()
                processed = list(chat.processed_message_sids or [])
                if message_sid and message_sid in processed:
                    return {"response": chat.last_response or "", "duplicate": True}
                state, history = dict(chat.state or {}), list(chat.history or [])
                expired = chat.expires_at <= now
                revision = chat.turn_revision

            if expired:
                selected = state.get("selected_reservation")
                state = {"selected_reservation": selected} if selected else {}
                history = []

            interpretation = self._interpret_for_turn(body, state, history)

            with get_db_session() as session:
                chat = session.execute(select(WhatsAppChatSession).where(
                    WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                    WhatsAppChatSession.phone_normalized == normalized_phone,
                ).with_for_update()).scalar_one()
                processed = list(chat.processed_message_sids or [])
                if message_sid and message_sid in processed:
                    return {"response": chat.last_response or "", "duplicate": True}
                if chat.turn_revision != revision:
                    logger.info("whatsapp_chatbot_session_conflict retry=true phone_suffix=%s attempt=%d",
                                normalized_phone[-3:], attempt + 1)
                    continue

                if chat.rate_window_started_at <= now - RATE_WINDOW:
                    chat.rate_window_started_at, chat.rate_message_count = now, 0
                chat.rate_message_count += 1
                if chat.rate_message_count > RATE_LIMIT:
                    response, intent = (
                        "Has enviado demasiados mensajes seguidos. Inténtalo de nuevo más tarde.",
                        "rate_limited",
                    )
                else:
                    state["_turn_index"] = int(state.get("_turn_index") or 0) + 1
                    token = None
                    if isinstance(self._reservations, ServicioReservasReal):
                        transactional = ServicioReservasReal(
                            PostgresRepository(session_factory=lambda: session)
                        )
                        token = self._transactional_reservations.set(transactional)
                    try:
                        response, intent = self._process(body, phone, state, history, interpretation)
                    finally:
                        if token is not None:
                            self._transactional_reservations.reset(token)

                if message_sid:
                    processed.append(message_sid)
                    chat.processed_message_sids = processed[-MAX_PROCESSED_SIDS:]
                chat.state = state
                history.extend(({"role": "user", "content": body}, {"role": "assistant", "content": response}))
                chat.history = history[-MAX_HISTORY_ITEMS:]
                chat.last_response = response[:MAX_RESPONSE_LENGTH]
                chat.expires_at = now + SESSION_TTL
                chat.turn_revision += 1
                chat.updated_at = datetime.now(timezone.utc)
                logger.info("whatsapp_chatbot_message restaurant_id=%s phone_suffix=%s intent=%s attempt=%d",
                            Config.RESTAURANT_ID, normalized_phone[-3:], intent, attempt + 1)
                result = {"response": chat.last_response, "duplicate": False, "intent": intent}
                # Diagnóstico estructurado para el simulador y logs internos.
                # El webhook únicamente usa ``response`` y no expone estos datos.
                if state.get("reservation_id") is not None:
                    result["reservation_id"] = state["reservation_id"]
                    result["selection_source"] = state.get("selection_source")
                return result

        # Contención continua: no se llegó a _process, por tanto no hubo
        # ninguna mutación de reserva.
        return {"response": "Estoy procesando otro mensaje tuyo. Vuelve a intentarlo en unos segundos.", "duplicate": False}
