"""Bounded WhatsApp tool loop with short database claims, no network under row locks."""
import time
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from google.genai import types
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import WhatsAppChatSession
from alchify_clinics.appointments.service import phone as normalize_phone
from alchify_clinics.appointments.domain import AppointmentDomainError
from alchify_clinics.voice.live.orchestrator import LiveTurnOrchestrator
from alchify_clinics.voice.live.tools import obtener_herramientas_live
from alchify_clinics.core.prompts import crear_system_prompt


class WhatsAppChatbotService:
    def __init__(self, client=None):
        self.client = client

    def _row(self, db, tel):
        return db.scalar(
            select(WhatsAppChatSession)
            .where(
                WhatsAppChatSession.clinic_id == Config.CLINIC_ID,
                WhatsAppChatSession.phone_normalized == tel,
            )
            .with_for_update()
        )

    def _respond(self, phone, body, state, history):
        runner = LiveTurnOrchestrator(telefono_llamante=phone, state=state)
        runner.registrar_turno_cliente(body)
        contents = [
            types.Content(role=v["role"], parts=[types.Part(text=v["text"])])
            for v in history[-8:]
        ] + [types.Content(role="user", parts=[types.Part(text=body)])]
        started = time.monotonic()
        response_text = "No he podido completar la consulta. Inténtalo de nuevo."
        instruction = crear_system_prompt()
        for _ in range(6):
            remaining = 8 - (time.monotonic() - started)
            if remaining < 0.1:
                break
            from google import genai

            client = self.client or genai.Client(
                vertexai=True,
                project=Config.GCP_PROJECT_ID,
                location=Config.GEMINI_WHATSAPP_LOCATION,
                http_options=types.HttpOptions(
                    api_version="v1", timeout=max(100, int(min(7, remaining) * 1000))
                ),
            )
            answer = client.models.generate_content(
                model=Config.GEMINI_WHATSAPP_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=instruction,
                    tools=obtener_herramientas_live(),
                    temperature=0.2,
                    max_output_tokens=700,
                ),
            )
            calls = answer.function_calls
            if not calls:
                response_text = answer.text or response_text
                break
            contents.append(answer.candidates[0].content)
            parts = []
            for call in calls:
                if time.monotonic() - started >= 8:
                    result = {"error": "tiempo_agotado"}
                else:
                    try:
                        result = runner.run(call.name, dict(call.args or {}))
                    except AppointmentDomainError as error:
                        result = {"error": error.code, "message": error.message}
                parts.append(
                    types.Part.from_function_response(name=call.name, response=result)
                )
            contents.append(types.Content(role="user", parts=parts))
        runner.registrar_turno_asistente(response_text)
        return response_text[:1600]

    def process_message(self, *, phone, body, message_sid=""):
        tel = normalize_phone(phone)
        now = datetime.now(timezone.utc)
        if not message_sid or not body.strip() or len(body) > 1000:
            return {"response": "Mensaje inválido.", "duplicate": False}
        with get_db_session() as db:
            db.execute(
                insert(WhatsAppChatSession)
                .values(
                    clinic_id=Config.CLINIC_ID,
                    phone_normalized=tel,
                    expires_at=now + timedelta(hours=24),
                )
                .on_conflict_do_nothing(
                    index_elements=["clinic_id", "phone_normalized"]
                )
            )
        with get_db_session() as db:
            chat = self._row(db, tel)
            if message_sid in chat.processed_message_sids:
                return {"response": chat.last_response, "duplicate": True}
            claim = dict(chat.state or {}).get("_processing")
            if claim and claim["expires"] > time.time():
                return {
                    "response": "Estoy atendiendo tu mensaje anterior. Espera un momento.",
                    "duplicate": False,
                }
            if chat.rate_window_started_at <= now - timedelta(
                minutes=Config.WHATSAPP_RATE_WINDOW_MINUTES
            ):
                chat.rate_message_count = 0
                chat.rate_window_started_at = now
            chat.rate_message_count += 1
            if chat.rate_message_count > Config.WHATSAPP_RATE_LIMIT:
                return {
                    "response": "Has enviado demasiados mensajes. Inténtalo más tarde.",
                    "duplicate": False,
                }
            state = dict(chat.state) if chat.expires_at > now else {}
            history = list(chat.history) if chat.expires_at > now else []
            state.pop("_processing", None)
            state["origin"] = "whatsapp"
            chat.state = {
                **state,
                "_processing": {"sid": message_sid, "expires": time.time() + 30},
            }
        try:
            response_text = self._respond(tel, body, state, history)
        except Exception:
            with get_db_session() as db:
                chat = self._row(db, tel)
                if (
                    dict(chat.state or {}).get("_processing", {}).get("sid")
                    == message_sid
                ):
                    cleaned = dict(chat.state)
                    cleaned.pop("_processing", None)
                    chat.state = cleaned
            raise
        with get_db_session() as db:
            chat = self._row(db, tel)
            if dict(chat.state or {}).get("_processing", {}).get("sid") != message_sid:
                return {
                    "response": "La sesión ha cambiado. Consulta tus citas antes de continuar.",
                    "duplicate": False,
                }
            chat.state = state
            chat.history = (
                history
                + [
                    {"role": "user", "text": body},
                    {"role": "model", "text": response_text},
                ]
            )[-8:]
            chat.last_response = response_text
            chat.processed_message_sids = (chat.processed_message_sids + [message_sid])[
                -100:
            ]
            chat.turn_revision += 1
            chat.expires_at = now + timedelta(hours=24)
        return {"response": response_text, "duplicate": False, "intent": "conversation"}
