"""Router HTTP que adapta los webhooks de Twilio al chatbot."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.exc import SQLAlchemyError

from alchify_clinics.config import Config
from alchify_clinics.billing.runtime import BillingUsageService
from alchify_clinics.messaging.whatsapp import _enviar as whatsapp_enviar_directo
from .service import WhatsAppChatbotService

logger = logging.getLogger(__name__)


def create_whatsapp_chatbot_router(
    validate_form: Callable[[Request], Awaitable[object]],
) -> APIRouter:
    router = APIRouter()

    async def send(destination: str, message: str, *, message_sid: str = "") -> bool:
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(whatsapp_enviar_directo, destination, message),
                timeout=2,
            )
            if not result or not result.get("ok"):
                logger.warning(
                    "whatsapp_chatbot_twilio_send_failed sid_suffix=%s kind=%s",
                    message_sid[-6:] if message_sid else "none",
                    (result or {}).get("error", "unknown"),
                )
                return False
            logger.info(
                "whatsapp_chatbot_twilio_send_completed sid_suffix=%s provider_sid_suffix=%s",
                message_sid[-6:] if message_sid else "none",
                str(result.get("provider_sid") or "")[-6:] or "unknown",
            )
            return True
        except Exception as error:
            logger.warning(
                "whatsapp_chatbot_twilio_send_failed sid_suffix=%s kind=%s",
                message_sid[-6:] if message_sid else "none",
                type(error).__name__,
            )
            return False

    @router.get("/whatsapp/reply", operation_id="whatsapp_reply_get")
    @router.post("/whatsapp/reply", operation_id="whatsapp_reply_post")
    async def whatsapp_reply(request: Request):
        form = await validate_form(request)
        phone = str(form.get("From", ""))
        body = (
            form.get("Body")
            or form.get("ButtonText")
            or form.get("ButtonPayload")
            or ""
        ).strip()
        sid = str(form.get("MessageSid") or form.get("SmsMessageSid") or "").strip()
        logger.info(
            "whatsapp_chatbot_webhook_received sid_suffix=%s",
            sid[-6:] if sid else "none",
        )
        if not Config.WHATSAPP_CHATBOT_ENABLED:
            logger.info("whatsapp_chatbot_disabled")
            return PlainTextResponse("")
        chatbot = (
            getattr(request.app.state, "whatsapp_chatbot_service", None)
            or WhatsAppChatbotService()
        )
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    chatbot.process_message, phone=phone, body=body, message_sid=sid
                ),
                timeout=10,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "whatsapp_chatbot_webhook_timeout sid_suffix=%s",
                sid[-6:] if sid else "none",
            )
            await send(
                phone,
                "Estoy tardando más de lo habitual. Inténtalo de nuevo en unos minutos o llámanos.",
                message_sid=sid,
            )
        except SQLAlchemyError as error:
            logger.warning(
                "whatsapp_chatbot_db_error sid_suffix=%s kind=%s",
                sid[-6:] if sid else "none",
                type(error).__name__,
            )
            await send(
                phone,
                "Ahora mismo no puedo acceder a las citas. Inténtalo de nuevo en unos minutos.",
                message_sid=sid,
            )
        except Exception as error:
            logger.exception(
                "whatsapp_chatbot_internal_error sid_suffix=%s kind=%s",
                sid[-6:] if sid else "none",
                type(error).__name__,
            )
            await send(
                phone,
                "Ahora mismo no puedo responder. Inténtalo de nuevo en unos minutos o llámanos.",
                message_sid=sid,
            )
        else:
            if (
                not result.get("duplicate")
                and result.get("intent")
                and result.get("intent") != "rate_limited"
                and sid
            ):
                await asyncio.to_thread(
                    BillingUsageService().record_capability,
                    "whatsapp-ai",
                    reference=f"twilio:chatbot:{sid}",
                    source="twilio-whatsapp-chatbot",
                    details={"provider": "twilio", "kind": "inbound_interaction"},
                )
            if not result.get("duplicate") and result.get("response"):
                await send(phone, result["response"], message_sid=sid)
        return PlainTextResponse("")

    return router
