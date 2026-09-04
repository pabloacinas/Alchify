"""Router HTTP que adapta los webhooks de Twilio al chatbot."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.exc import SQLAlchemyError

from alchify.config import Config
from alchify.billing.runtime import BillingEntitlementService, BillingUsageService
from alchify.messaging.whatsapp import _enviar as whatsapp_enviar_directo
from .service import WhatsAppChatbotService

logger = logging.getLogger(__name__)


def create_whatsapp_chatbot_router(validate_form: Callable[[Request], Awaitable[object]]) -> APIRouter:
    router = APIRouter()

    async def send(destination: str, message: str) -> bool:
        try:
            result = await asyncio.wait_for(asyncio.to_thread(whatsapp_enviar_directo, destination, message), timeout=2)
            if not result or not result.get("ok"):
                logger.warning("whatsapp_chatbot_twilio_send_failed kind=%s", (result or {}).get("error", "unknown"))
                return False
            return True
        except Exception as error:
            logger.warning("whatsapp_chatbot_twilio_send_failed kind=%s", type(error).__name__)
            return False

    @router.get("/whatsapp/reply", operation_id="whatsapp_reply_get")
    @router.post("/whatsapp/reply", operation_id="whatsapp_reply_post")
    async def whatsapp_reply(request: Request):
        form = await validate_form(request)
        phone = str(form.get("From", ""))
        body = (form.get("Body") or form.get("ButtonText") or form.get("ButtonPayload") or "").strip()
        sid = str(form.get("MessageSid") or form.get("SmsMessageSid") or "").strip()
        if not Config.WHATSAPP_CHATBOT_ENABLED:
            logger.info("whatsapp_chatbot_disabled")
            return PlainTextResponse("")
        transport = await asyncio.to_thread(BillingEntitlementService().check, "whatsapp")
        assistant = await asyncio.to_thread(BillingEntitlementService().check, "whatsapp-ai")
        if not transport.allowed or not assistant.allowed:
            logger.info("whatsapp_chatbot_entitlement_denied transport=%s assistant=%s", transport.reason, assistant.reason)
            return PlainTextResponse("")
        chatbot = getattr(request.app.state, "whatsapp_chatbot_service", None) or WhatsAppChatbotService()
        try:
            result = await asyncio.wait_for(asyncio.to_thread(chatbot.process_message, phone=phone, body=body, message_sid=sid), timeout=10)
        except asyncio.TimeoutError:
            await send(phone, "Estoy tardando más de lo habitual. Inténtalo de nuevo en unos minutos o llámanos.")
        except SQLAlchemyError as error:
            logger.warning("whatsapp_chatbot_db_error kind=%s", type(error).__name__)
            await send(phone, "Ahora mismo no puedo acceder a las reservas. Inténtalo de nuevo en unos minutos.")
        except Exception as error:
            logger.exception("whatsapp_chatbot_internal_error kind=%s", type(error).__name__)
            await send(phone, "Ahora mismo no puedo responder. Inténtalo de nuevo en unos minutos o llámanos.")
        else:
            if not result.get("duplicate") and result.get("intent") and result.get("intent") != "rate_limited" and sid:
                await asyncio.to_thread(
                    BillingUsageService().record_capability,
                    "whatsapp-ai",
                    reference=f"twilio:chatbot:{sid}",
                    source="twilio-whatsapp-chatbot",
                    details={"provider": "twilio", "kind": "inbound_interaction"},
                )
            if not result.get("duplicate") and result.get("response"):
                await send(phone, result["response"])
        return PlainTextResponse("")

    return router
