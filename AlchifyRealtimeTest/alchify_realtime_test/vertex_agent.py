from __future__ import annotations

import asyncio
import json
from collections import Counter
from typing import Any, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from .models import AgentTurn, QualitativeReview, TestIntent, TranscriptTurn
from .settings import Settings


T = TypeVar("T", bound=BaseModel)


class VertexTestAgent:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = genai.Client(
            vertexai=True,
            project=settings.gcp_project_id,
            location=settings.test_agent_location,
            http_options=types.HttpOptions(api_version="v1"),
        )
        self.usage: Counter[str] = Counter()

    async def invent_intent(self, restaurant_context: dict[str, Any]) -> TestIntent:
        prompt = f"""
Eres un probador autónomo y creativo de un asistente de restaurante.
Inventa un caso nuevo y coherente sin seguir un catálogo fijo. Puedes probar una reserva,
consulta, modificación, cancelación, una conversación difícil o una combinación. Varía
personalidad, claridad, educación y forma de hablar. Si quieres modificar o cancelar una
reserva, marca requires_existing_reservation=true. No intentes transferencias a humanos.
Devuelve un objetivo que pueda realizarse conversando de forma natural por el canal indicado.

Contexto disponible del restaurante:
{json.dumps(restaurant_context, ensure_ascii=False)}
""".strip()
        return await self._generate(prompt, TestIntent, temperature=1.0)

    async def next_turn(
        self,
        intent: TestIntent,
        transcript: list[TranscriptTurn],
        seeded_reservation: dict[str, Any] | None,
        latest_tools: list[dict[str, Any]] | None = None,
    ) -> AgentTurn:
        history = [{"role": item.role, "text": item.text} for item in transcript]
        prompt = f"""
Representas al cliente descrito abajo. Responde únicamente como ese cliente, sin explicar
que eres una IA ni revelar el plan de prueba. Mantén coherencia con lo ya dicho, pero aplica
el comportamiento elegido. No decidas end_session=true solo porque Alchi haya comprobado
disponibilidad o haya preparado una propuesta: si el objetivo es reservar, modificar o
cancelar, continúa hasta una confirmación final o un rechazo explícito. Cuando Alchi recite
un resumen correcto y pregunte si es correcto, responde con una aceptación clara como
"Sí, correcto" para completar la operación. Decide end_session=true únicamente cuando el
objetivo haya terminado, Alchi no pueda avanzar razonablemente tras varios intentos, o
quieras abandonar de forma deliberada. No inventes haber oído cosas ausentes.

PLAN DEL CLIENTE:
{intent.model_dump_json(indent=2)}

RESERVA PREEXISTENTE DISPONIBLE (solo si existe):
{json.dumps(seeded_reservation, ensure_ascii=False)}

ESTADO INTERNO DE PRUEBA (nunca lo menciones al hablar):
{json.dumps(latest_tools or [], ensure_ascii=False, default=str)}

Si el estado interno indica una propuesta preparada y Alchi acaba de recitar el
resumen, confirma de forma breve y clara. Si indica una operación confirmada con
éxito, termina la conversación.

CONVERSACIÓN:
{json.dumps(history, ensure_ascii=False)}
""".strip()
        return await self._generate(prompt, AgentTurn, temperature=0.9)

    async def review(
        self,
        intent: TestIntent,
        transcript: list[TranscriptTurn],
        tools: list[dict[str, Any]],
    ) -> QualitativeReview:
        prompt = f"""
Actúa como revisor independiente de calidad conversacional. Examina si Alchi comprendió al
cliente, fue natural, breve, no repitió preguntas, no sonó rígido y mantuvo los hechos. Solo
señala problemas respaldaldos por evidencia literal. No decidas si la base de datos quedó
correcta: eso lo valida otro sistema. Si no hay defectos cualitativos, devuelve issues vacío.

OBJETIVO: {intent.model_dump_json()}
TRANSCRIPCIÓN: {json.dumps([item.__dict__ for item in transcript], ensure_ascii=False)}
HERRAMIENTAS: {json.dumps(tools, ensure_ascii=False, default=str)}
""".strip()
        return await self._generate(prompt, QualitativeReview, temperature=0.2)

    async def _generate(self, prompt: str, schema: type[T], *, temperature: float) -> T:
        response = await asyncio.to_thread(
            self.client.models.generate_content,
            model=self.settings.test_agent_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=2048,
                response_mime_type="application/json",
                response_schema=schema,
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
            ),
        )
        self._record_usage(getattr(response, "usage_metadata", None))
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        if parsed is not None:
            return schema.model_validate(parsed)
        if not response.text:
            raise RuntimeError("Vertex devolvió una respuesta estructurada vacía.")
        return schema.model_validate_json(response.text)

    def _record_usage(self, metadata) -> None:
        if metadata is None:
            return
        fields = {
            "prompt_tokens": "prompt_token_count",
            "output_tokens": "candidates_token_count",
            "total_tokens": "total_token_count",
            "thought_tokens": "thoughts_token_count",
        }
        for key, attribute in fields.items():
            value = getattr(metadata, attribute, 0) or 0
            self.usage[key] += int(value)

    def usage_snapshot(self) -> dict[str, int]:
        return dict(self.usage)
