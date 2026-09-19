"""Adaptador Gemini para interpretar mensajes de WhatsApp."""
from __future__ import annotations
import json
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from google import genai
from google.genai.types import GenerateContentConfig, HttpOptions, ThinkingConfig
from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.restaurant.runtime import get_restaurant_config
from .contracts import INTERPRETATION_SCHEMA, MAX_CONTEXT_CHARS, MAX_HISTORY_ITEMS, SESSION_TTL, _codigo_cancelacion_rapida, _greeting, _interpretation_empty, _parse_interpretation, normalizar_interpretacion

logger = logging.getLogger(__name__)
_vertex_client = None

def _get_vertex_client():
    global _vertex_client
    if _vertex_client is None:
        _vertex_client = genai.Client(
            vertexai=True,
            project=Config.GCP_PROJECT_ID,
            location=Config.GEMINI_WHATSAPP_LOCATION,
            # Dos intentos caben en el presupuesto de 12 s del webhook.
            http_options=HttpOptions(api_version="v1", timeout=4000),
        )
    return _vertex_client

class InterpreterMixin:
    def _interpret_with_vertex(self, body: str, state: dict, history: list) -> dict:
        restaurant = get_restaurant_config()
        restaurant_now = datetime.now(ZoneInfo(restaurant.timezone))
        prompt = crear_system_prompt()
        if len(prompt) > MAX_CONTEXT_CHARS:
            prompt = (
                prompt[: MAX_CONTEXT_CHARS - 5000]
                + "\n\n[Contexto recortado por límite de tamaño]\n\n"
                + prompt[-5000:]
            )
        instruction = f"""
Eres el intérprete del chatbot de WhatsApp de {restaurant.name}.
Fecha y hora autoritativas del restaurante: {restaurant_now.isoformat()}.
Puedes interpretar solicitudes para crear reservas, pero nunca cambiar el nombre o el teléfono de
una reserva existente. Clasifica la petición y extrae únicamente el nombre que el cliente indique
explícitamente, fecha ISO YYYY-MM-DD, hora HH:MM, personas, ubicación, observaciones y código. Nunca extraigas ni
propongas un teléfono: el backend usa de forma segura el número remitente. Para preguntas sobre el
local, responde de forma breve usando exclusivamente el contexto anterior. No afirmes que una
reserva se ha creado, modificado o cancelado: el backend lo hará tras una confirmación independiente.
Cuando haya una propuesta pendiente, interpreta `confirm` o `reject` por el sentido completo
del mensaje, no por una palabra o fórmula literal. Una corrección, duda o pregunta no confirma
la propuesta; una aceptación natural sí puede hacerlo aunque no diga «sí».
La intención explícita del mensaje actual prevalece sobre el estado anterior. Marca intent_explicit=true sólo
cuando el cliente expresa en este turno una acción nueva; una cifra o un dato aislado que completa la pregunta
anterior no es una intención explícita. Si un número puede ser razonablemente hora o personas, no lo asignes:
incluye ambos campos en ambiguous_fields. No conviertas AM en PM ni completes datos dudosos.
Separa la reserva mencionada en reservation_reference de los nuevos valores solicitados. Por ejemplo, en
«la reserva de hoy a las 23, cámbiala a las 22» la referencia usa 23:00 y el slot time usa 22:00.
En slot_evidence copia sólo el fragmento literal que sustenta cada slot; sin evidencia, deja el slot en null.
Estado técnico actual: {json.dumps(state, ensure_ascii=False, default=str)}
Historial reciente: {json.dumps(history[-MAX_HISTORY_ITEMS:], ensure_ascii=False)}
Mensaje del cliente: {body}
"""
        started = time.perf_counter()
        client = _get_vertex_client()
        request = dict(
            model=Config.GEMINI_WHATSAPP_MODEL,
            contents=f"{prompt}\n\n{instruction}",
            config=GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=500,
                response_mime_type="application/json",
                response_json_schema=INTERPRETATION_SCHEMA,
                thinking_config=ThinkingConfig(thinking_budget=0),
            ),
        )
        try:
            response = client.models.generate_content(**request)
        except Exception as error:
            logger.warning("whatsapp_chatbot_vertex_failed kind=%s", type(error).__name__)
            return _interpretation_empty()
        logger.info("whatsapp_chatbot_vertex latency_ms=%d", round((time.perf_counter() - started) * 1000))
        try:
            return normalizar_interpretacion(_parse_interpretation(response))
        except (json.JSONDecodeError, ValueError):
            logger.warning("whatsapp_chatbot_vertex_invalid_json retry=true")
            retry_instruction = (
                f"{instruction}\n\nIMPORTANTE: devuelve exclusivamente un objeto JSON válido, completo y compacto. "
                "No uses markdown ni texto fuera del objeto. Si no sabes la respuesta, usa null."
            )
            retry_request = {**request, "contents": f"{prompt}\n\n{retry_instruction}"}
            try:
                retry_response = client.models.generate_content(**retry_request)
                return normalizar_interpretacion(_parse_interpretation(retry_response))
            except (json.JSONDecodeError, ValueError):
                logger.error("whatsapp_chatbot_vertex_invalid_json retry=false")
                return _interpretation_empty()
            except Exception as error:
                logger.warning("whatsapp_chatbot_vertex_retry_failed kind=%s", type(error).__name__)
                return _interpretation_empty()

    def _interpret_for_turn(self, body: str, state: dict, history: list) -> dict:
        """Evita red para comandos cuyo significado ya es determinista."""
        mode = str(state.get("mode") or "idle")
        if _codigo_cancelacion_rapida(body) or (mode == "idle" and _greeting(body)):
            return _interpretation_empty()
        return self._interpreter(body, state, history)
