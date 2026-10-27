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
from alchify.reservations.providers.contract import ProviderError
from alchify.reservations.normalization import nombre_coincide
from alchify.voice.live.tools import ejecutar_herramienta_live
from alchify.voice.live.response_policy import public_tool_payload
from .contracts import MAX_BODY_LENGTH, MAX_HISTORY_ITEMS, MAX_PROCESSED_SIDS, MAX_RESPONSE_LENGTH, SESSION_TTL, _normalizar_telefono
from .conversation import ConversationMixin
from .interpreter import InterpreterMixin
from .reservation_flows import ReservationFlowsMixin
from .selection import SelectionMixin
from .session_store import WhatsAppSessionStore
from .agent import WhatsAppConversationAgent
logger = logging.getLogger(__name__)


def _truncate_response(response: str) -> str:
    """Acorta sin dejar una palabra o elemento de lista partido."""
    response = str(response or "")
    if len(response) <= MAX_RESPONSE_LENGTH:
        return response
    candidate = response[: MAX_RESPONSE_LENGTH - 1].rstrip()
    for separator in ("\n", ". ", " "):
        boundary = candidate.rfind(separator)
        if boundary >= len(candidate) - 300:
            if separator == "\n":
                return candidate[:boundary].rstrip() + "\n…"
            if separator == ". ":
                return candidate[: boundary + 1].rstrip() + " …"
            candidate = candidate[:boundary].rstrip(" ,:;-")
            break
    return candidate + "…"

class WhatsAppChatbotService(ConversationMixin, ReservationFlowsMixin, SelectionMixin, InterpreterMixin):
    def __init__(self, reservation_service=None, interpreter=None, session_store=None, conversation_agent=None, pedido_service=None):
        from alchify.pedidos.service import ServicioPedidos
        self._pedidos = pedido_service or ServicioPedidos()
        self._transactional_pedidos = ContextVar(f"whatsapp_pedidos_{id(self)}", default=None)
        self._reservations = reservation_service or ServicioReservasReal()
        self._transactional_reservations = ContextVar(f"whatsapp_reservations_{id(self)}", default=None)
        self._interpreter = interpreter or self._interpret_with_vertex
        self._sessions = session_store or WhatsAppSessionStore()
        # Los intérpretes inyectados se conservan para compatibilidad con los
        # dobles y pruebas del flujo antiguo; producción usa tool calling.
        self._agent = conversation_agent or (WhatsAppConversationAgent(self) if interpreter is None else None)

    @property
    def reservations(self):
        return self._transactional_reservations.get() or self._reservations

    @property
    def pedidos(self):
        return self._transactional_pedidos.get() or self._pedidos

    def process_message(self, *, phone: str, body: str, message_sid: str = "") -> dict:
        normalized_phone = _normalizar_telefono(phone)
        if len(normalized_phone) != 9:
            return {"response": "No he podido identificar tu número de teléfono.", "duplicate": False}
        body = str(body or "").strip()
        if not body:
            return {"response": "Escribe tu consulta para que pueda ayudarte.", "duplicate": False}
        if len(body) > MAX_BODY_LENGTH:
            return {"response": "El mensaje es demasiado largo. Resúmelo en menos de 1.000 caracteres.", "duplicate": False}

        if message_sid:
            from alchify.database.models import MessageDelivery
            with get_db_session() as session:
                existing = session.scalar(select(MessageDelivery.id).where(
                    MessageDelivery.payload['request_sid'].astext == message_sid,
                    MessageDelivery.payload['session_phone'].astext == normalized_phone,
                ).limit(1))
                if existing:
                    return {"response":"", "duplicate":True, "queued_response":True}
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

        # Optimistic read -> ejecución -> locked compare/apply. En integrated,
        # tanto Gemini como CoverManager se ejecutan fuera del bloqueo de fila;
        # la operación remota usa la clave durable de la propuesta para impedir
        # un segundo envío si dos workers reciben la misma confirmación.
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

            interpretation = None if self._agent else self._interpret_for_turn(body, state, history)

            integrated_turn = None
            if Config.ALCHIFY_MODE == "integrated":
                # Reserva el cupo bajo un bloqueo corto y libera la sesión antes
                # de cualquier llamada de red o escritura remota.
                with get_db_session() as session:
                    chat = session.execute(select(WhatsAppChatSession).where(
                        WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                        WhatsAppChatSession.phone_normalized == normalized_phone,
                    ).with_for_update()).scalar_one()
                    processed = list(chat.processed_message_sids or [])
                    if message_sid and message_sid in processed:
                        return {"response": chat.last_response or "", "duplicate": True}
                    if chat.turn_revision != revision:
                        logger.info(
                            "whatsapp_chatbot_session_conflict retry=true phone_suffix=%s attempt=%d",
                            normalized_phone[-3:], attempt + 1,
                        )
                        continue
                    rate_window = timedelta(minutes=Config.WHATSAPP_RATE_WINDOW_MINUTES)
                    if chat.rate_window_started_at <= now - rate_window:
                        chat.rate_window_started_at, chat.rate_message_count = now, 0
                    chat.rate_message_count += 1
                    allowed = chat.rate_message_count <= Config.WHATSAPP_RATE_LIMIT

                if not allowed:
                    integrated_turn = (
                        "Has enviado demasiados mensajes seguidos. Inténtalo de nuevo más tarde.",
                        "rate_limited",
                    )
                else:
                    state["_turn_index"] = int(state.get("_turn_index") or 0) + 1
                    try:
                        if self._agent:
                            integrated_turn = self._agent.run(
                                body=body, phone=phone, state=state, history=history, message_sid=message_sid,
                            )
                        else:
                            integrated_turn = self._process(body, phone, state, history, interpretation)
                    except ProviderError:
                        integrated_turn = (
                            "Ahora no puedo consultar el sistema de reservas. Inténtalo más tarde o contacta con el restaurante.",
                            "provider_unavailable",
                        )

            with get_db_session() as session:
                chat = session.execute(select(WhatsAppChatSession).where(
                    WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                    WhatsAppChatSession.phone_normalized == normalized_phone,
                ).with_for_update()).scalar_one()
                processed = list(chat.processed_message_sids or [])
                if message_sid and message_sid in processed:
                    return {"response": chat.last_response or "", "duplicate": True}
                if chat.turn_revision != revision:
                    if integrated_turn is not None:
                        # La respuesta actual se devuelve, pero no se pisa un
                        # turno más reciente. Las mutaciones ya están protegidas
                        # por reservation_provider_operations.
                        response, intent = integrated_turn
                        return {
                            "response": _truncate_response(response),
                            "duplicate": False,
                            "intent": intent,
                        }
                    logger.info("whatsapp_chatbot_session_conflict retry=true phone_suffix=%s attempt=%d",
                                normalized_phone[-3:], attempt + 1)
                    continue

                if integrated_turn is not None:
                    response, intent = integrated_turn
                else:
                    rate_window = timedelta(minutes=Config.WHATSAPP_RATE_WINDOW_MINUTES)
                    if chat.rate_window_started_at <= now - rate_window:
                        chat.rate_window_started_at, chat.rate_message_count = now, 0
                    chat.rate_message_count += 1
                if integrated_turn is None and chat.rate_message_count > Config.WHATSAPP_RATE_LIMIT:
                    response, intent = (
                        "Has enviado demasiados mensajes seguidos. Inténtalo de nuevo más tarde.",
                        "rate_limited",
                    )
                elif integrated_turn is None:
                    state["_turn_index"] = int(state.get("_turn_index") or 0) + 1
                    token = None
                    from alchify.pedidos.service import ServicioPedidos
                    pedido_token = self._transactional_pedidos.set(ServicioPedidos(session, self._pedidos.clock))
                    if (
                        isinstance(self._reservations, ServicioReservasReal)
                        and Config.ALCHIFY_MODE != "integrated"
                    ):
                        transactional = ServicioReservasReal(
                            PostgresRepository(session_factory=lambda: session)
                        )
                        token = self._transactional_reservations.set(transactional)
                    try:
                        if self._agent:
                            response, intent = self._agent.run(
                                body=body, phone=phone, state=state, history=history, message_sid=message_sid,
                            )
                        else:
                            response, intent = self._process(body, phone, state, history, interpretation)
                    finally:
                        self._transactional_pedidos.reset(pedido_token)
                        if token is not None:
                            self._transactional_reservations.reset(token)

                if message_sid:
                    processed.append(message_sid)
                    chat.processed_message_sids = processed[-MAX_PROCESSED_SIDS:]
                pedido_turn = intent.startswith('pedido_')
                integrated_reply = state.pop('_pedido_respuesta_integrada', False)
                chat.state = state
                history.extend(({"role": "user", "content": body}, {"role": "assistant", "content": response}))
                chat.history = history[-MAX_HISTORY_ITEMS:]
                chat.last_response = response if pedido_turn else _truncate_response(response)
                chat.expires_at = now + SESSION_TTL
                chat.turn_revision += 1
                chat.updated_at = datetime.now(timezone.utc)
                logger.info(
                    "whatsapp_chatbot_message restaurant_id=%s phone_suffix=%s sid_suffix=%s intent=%s attempt=%d",
                    Config.RESTAURANT_ID, normalized_phone[-3:], message_sid[-6:] if message_sid else "none",
                    intent, attempt + 1,
                )
                result = {"response": chat.last_response, "duplicate": False, "intent": intent}
                if pedido_turn:
                    from alchify.pedidos.messaging import encolar_respuesta
                    session.flush()
                    proposal = (state.get('pedido') or {}).get('propuesta') or {}
                    if not integrated_reply:
                        encolar_respuesta(session, chat, response, message_sid, proposal.get('id') if intent == 'pedido_propuesta' else None)
                    result['queued_response'] = True
                # Diagnóstico estructurado para el simulador y logs internos.
                # El webhook únicamente usa ``response`` y no expone estos datos.
                if state.get("reservation_id") is not None:
                    result["reservation_id"] = state["reservation_id"]
                    result["selection_source"] = state.get("selection_source")
                return result

        # Contención continua: no se llegó a _process, por tanto no hubo
        # ninguna mutación de reserva.
        return {"response": "Estoy procesando otro mensaje tuyo. Vuelve a intentarlo en unos segundos.", "duplicate": False}

    # Adaptadores deterministas del agente. El estado persistido se reduce a
    # hechos: selección, borrador y propuesta. Los modos antiguos sólo se
    # usan internamente mientras se reutilizan los validadores ya probados.
    def _public_conversation_state(self, state):
        proposal = dict(state.get("proposal") or {})
        selected = dict(state.get("selected_reservation") or {})
        availability = dict(state.get("availability_query") or {})
        return {
            "gestion": state.get('gestion'),
            "pedido": {key:value for key,value in (state.get('pedido',{}).get('datos') or {}).items() if key != 'telefono'},
            "pedido_actual": self._pedido_flow(state).estado_publico(),
            "pedido_pendiente_confirmacion": bool(state.get('pedido',{}).get('propuesta')),
            "reserva_seleccionada": selected.get("code"),
            "propuesta": {key: proposal.get(key) for key in ("operation", "fecha", "hora", "personas", "ubicacion") if proposal.get(key) is not None},
            "hay_propuesta_pendiente": bool(proposal),
            "consulta_disponibilidad": availability,
        }

    def _tool_list_owned(self, phone, name=None):
        reservations = self._owned_reservations(phone)
        if str(name or "").strip():
            reservations = [
                item for item in reservations
                if nombre_coincide(
                    item.get("nombre") or item.get("nombre_cliente"), name
                )
            ]
        visible = reservations[:10]
        return {
            "total": len(reservations),
            "mostradas": len(visible),
            "hay_mas": len(reservations) > len(visible),
            "items": [
                {
                    "codigo": item["codigo_confirmacion"],
                    "nombre": item.get("nombre") or item.get("nombre_cliente"),
                    "fecha": str(item["fecha"]),
                    "hora": str(item["hora"]),
                    "personas": item["personas"],
                    "ubicacion": self._location_name(item["ubicacion_id"]),
                }
                for item in visible
            ],
        }

    def _tool_check_availability(self, args, state=None):
        """Completa una consulta parcial y reutiliza el motor determinista de Live."""
        fields = {"fecha", "hora", "personas", "ubicacion"}
        previous = dict((state or {}).get("availability_query") or {}).get("datos") or {}
        data = {key: value for key, value in dict(previous).items() if key in fields}
        data.update({
            key: value for key, value in dict(args or {}).items()
            if key in fields and value is not None and str(value).strip()
        })
        manager = type("AvailabilityManager", (), {"servicio": self.reservations})()
        result = ejecutar_herramienta_live("comprobar_disponibilidad", data, manager)
        if result.get("estado") == "antelacion_insuficiente":
            result["transferencia_disponible"] = False
            result["respuesta"] = self._booking_notice_message(result)
        if state is not None:
            state["availability_query"] = {
                "datos": data,
                "estado": result.get("estado"),
                "datos_faltantes": list(result.get("datos_faltantes") or []),
            }
        return public_tool_payload("comprobar_disponibilidad", result)

    def _tool_select_owned(self, phone, state, code):
        reservation = self._select_owned(self._owned_reservations(phone), str(code or ""))
        if not reservation:
            return {"ok": False, "estado": "reserva_no_encontrada"}
        self._remember_selected(state, reservation, source="tool_list")
        return {"ok": True, "codigo": reservation["codigo_confirmacion"]}

    def _agent_interpretation(self, args, body):
        # Sólo datos de la tool call; el meridiem se prueba contra el texto
        # literal dentro de _prepare_create/_prepare_modify.
        names = {
            "nombre": "name", "fecha": "date", "hora": "time",
            "personas": "people", "ubicacion": "location",
            "observaciones": "notes",
        }
        interpreted = {
            names[key]: value for key, value in dict(args or {}).items()
            if key in names and value is not None
        }
        return {
            "intent": "create",
            "slot_evidence": {key: str(value) for key, value in interpreted.items()},
            "time_meridiem": self._meridiem_from_body(body),
            **interpreted,
        }

    def _tool_prepare_create(self, state, args, body):
        availability = dict(state.get("availability_query") or {})
        availability_data = dict(availability.get("datos") or {})
        if availability.get("estado") == "datos_incompletos":
            # Si la conversación estaba completando una consulta, comprobar
            # mesas siempre precede a pedir nombre o preparar una reserva.
            result = self._tool_check_availability(
                {**availability_data, **dict(args or {})}, state
            )
            return {
                "ok": True,
                "estado": "consulta_disponibilidad",
                "resultado": result,
            }
        proposal = dict(state.get("proposal") or {})
        data = dict(availability_data)
        data.update(dict(state.get("data") or proposal))
        if data.get("ubicacion_id") and not data.get("ubicacion"):
            data["ubicacion"] = data["ubicacion_id"]
        self._clear_flow(state, preserve_selection=False)
        state.update({"mode": "collect_create", "data": {key: value for key, value in data.items() if key in {"nombre", "fecha", "hora", "personas", "ubicacion", "ubicacion_id", "observaciones"}}})
        result = self._prepare_create(self._agent_interpretation(args, body), state)
        state.pop("mode", None)
        if state.get("proposal"):
            state["proposal_turn"] = state.get("_turn_index")
        return {"ok": True, "respuesta": result, "propuesta": self._public_conversation_state(state)["propuesta"]}

    def _tool_prepare_modify(self, phone, state, args, body):
        reservation = self._selected_owned(self._owned_reservations(phone), state)
        if not reservation:
            return {"ok": False, "estado": "seleccion_requerida"}
        previous = dict(state.get("proposal") or {})
        changes = dict(state.get("changes") or {})
        changes.update({key: previous[key] for key in ("fecha", "hora", "personas") if key in previous})
        if "ubicacion_id" in previous:
            changes["ubicacion"] = previous["ubicacion_id"]
        self._clear_flow(state)
        state.update({"mode": "collect_modify", "changes": changes})
        result = self._prepare_modify(reservation, self._agent_interpretation(args, body), state)
        state.pop("mode", None)
        if state.get("proposal"):
            state["proposal_turn"] = state.get("_turn_index")
        return {"ok": True, "respuesta": result, "propuesta": self._public_conversation_state(state)["propuesta"]}

    def _tool_prepare_cancel(self, phone, state):
        reservation = self._selected_owned(self._owned_reservations(phone), state)
        if not reservation:
            return {"ok": False, "estado": "seleccion_requerida"}
        result = self._prepare_cancel(reservation, state)
        state.pop("mode", None)
        if state.get("proposal"):
            state["proposal_turn"] = state.get("_turn_index")
        return {"ok": True, "respuesta": result, "propuesta": self._public_conversation_state(state)["propuesta"]}

    def _tool_confirm(self, phone, state):
        proposal = dict(state.get("proposal") or {})
        operation = proposal.get("operation")
        mode = {"create": "confirm_create", "modify": "confirm_modify", "cancel": "confirm_cancel"}.get(operation)
        if not mode:
            return {"ok": False, "estado": "propuesta_no_encontrada"}
        if int(state.get("_turn_index") or 0) <= int(state.get("proposal_turn") or 0):
            return {"ok": False, "estado": "propuesta_no_presentada"}
        state["mode"] = mode
        response = self._confirm_pending(state, phone)
        state.pop("mode", None)
        # El texto procede de la capa determinista y distingue explícitamente
        # éxito, conflicto de versión y disponibilidad perdida. No devolvemos
        # un booleano optimista: una propuesta puede desaparecer también al
        # invalidarse y Gemini debe atenerse al resultado real.
        return {"respuesta": response}


    def _pedido_flow(self, state):
        from alchify.pedidos.conversation import FlujoPedido
        return FlujoPedido(state.setdefault('pedido', {}), self.pedidos)

    def _tool_preparar_pedido(self, state, args, phone):
        if state.get('gestion') != 'pedido':
            self._clear_flow(state, preserve_selection=False)
            state['gestion'] = 'pedido'
        return self._pedido_flow(state).preparar(args, phone=_normalizar_telefono(phone), turn=state.get('_turn_index',0))

    def _tool_confirmar_pedido(self, state, phone, message_sid, proposal_id=None):
        result = self._pedido_flow(state).confirmar(turn=state.get('_turn_index',0), origen='whatsapp', proposal_id=proposal_id)
        if result.get('exito') and self.pedidos.session is not None:
            from alchify.database.models import MessageDelivery, NotificationEvent
            session = self.pedidos.session
            session.flush()
            delivery = session.scalar(select(MessageDelivery).join(NotificationEvent, NotificationEvent.id == MessageDelivery.event_id).where(
                NotificationEvent.pedido_id == result['pedido_id'], MessageDelivery.status == 'pending',
                MessageDelivery.payload['mensaje'].astext == 'aceptado',
            ))
            if delivery:
                same_phone = _normalizar_telefono(phone) == _normalizar_telefono(delivery.payload['telefono'])
                if delivery.channel == 'whatsapp' and same_phone:
                    delivery.payload = {**delivery.payload, 'request_sid':message_sid, 'session_phone':_normalizar_telefono(phone)}
                    state['_pedido_respuesta_integrada'] = True
                else:
                    result = {**result, 'respuesta':f"Pedido registrado con referencia {result['referencia']}."}
        return result
