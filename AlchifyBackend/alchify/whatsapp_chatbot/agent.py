"""Agente conversacional de WhatsApp con herramientas deterministas.

Gemini interpreta el turno y redacta la respuesta. Esta clase nunca le entrega
identificadores de otras reservas ni le permite escribir en la base de datos:
las herramientas operan sobre el teléfono y restaurante del webhook.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types
from google.genai.types import GenerateContentConfig, HttpOptions

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.restaurant.runtime import get_restaurant_config
from .contracts import MAX_CONTEXT_CHARS, MAX_HISTORY_ITEMS

logger = logging.getLogger(__name__)


class WhatsAppConversationAgent:
    """Bucle acotado de tool calling para un único turno de WhatsApp."""

    MAX_TOOL_ROUNDS = 4

    def __init__(self, service, client=None):
        self.service = service
        self._client = client

    def _vertex_client(self):
        if self._client is None:
            self._client = genai.Client(
                vertexai=True,
                project=Config.GCP_PROJECT_ID,
                location=Config.GEMINI_WHATSAPP_LOCATION,
                http_options=HttpOptions(api_version="v1", timeout=7000),
            )
        return self._client

    @staticmethod
    def _declarations():
        empty = {"type": "object", "properties": {}}
        reservation_fields = {
            "nombre": {"type": "string"}, "fecha": {"type": "string"},
            "hora": {"type": "string"}, "personas": {"type": "integer"},
            "ubicacion": {"type": "string"}, "observaciones": {"type": "string"},
        }
        change_fields = {key: value for key, value in reservation_fields.items()
                         if key not in {"nombre", "observaciones"}}
        return [types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name="listar_reservas_activas",
                description="Lista exclusivamente las reservas activas asociadas al remitente actual.",
                parameters_json_schema=empty,
            ),
            types.FunctionDeclaration(
                name="seleccionar_reserva",
                description="Selecciona una de las reservas devueltas por listar_reservas_activas. Usa su código exacto; no inventes códigos.",
                parameters_json_schema={"type": "object", "properties": {"codigo": {"type": "string"}}, "required": ["codigo"]},
            ),
            types.FunctionDeclaration(
                name="preparar_reserva",
                description="Incorpora datos expresados por el cliente, valida disponibilidad y prepara (sin crear) una propuesta. Si corrige una propuesta, llama a esta herramienta con el dato corregido antes de responder.",
                parameters_json_schema={"type": "object", "properties": reservation_fields},
            ),
            types.FunctionDeclaration(
                name="preparar_modificacion",
                description="Con una reserva ya seleccionada, incorpora cambios expresados por el cliente, valida y prepara (sin modificar) una nueva propuesta.",
                parameters_json_schema={"type": "object", "properties": change_fields},
            ),
            types.FunctionDeclaration(
                name="preparar_cancelacion",
                description="Con una reserva ya seleccionada, prepara su cancelación sin ejecutarla.",
                parameters_json_schema=empty,
            ),
            types.FunctionDeclaration(
                name="confirmar_propuesta",
                description="Ejecuta solamente una propuesta ya mostrada en un turno anterior cuando el cliente ha dado una aceptación clara y no ha corregido ningún dato en este turno.",
                parameters_json_schema=empty,
            ),
            types.FunctionDeclaration(
                name="rechazar_propuesta",
                description="Descarta una propuesta sólo cuando el cliente ha rechazado claramente continuar.",
                parameters_json_schema=empty,
            ),
        ])]

    def _instruction(self, body, state, history):
        restaurant = get_restaurant_config()
        now = datetime.now(ZoneInfo(restaurant.timezone)).isoformat()
        context = crear_system_prompt()
        if len(context) > MAX_CONTEXT_CHARS:
            context = context[:MAX_CONTEXT_CHARS]
        # Sólo se expone estado conversacional, nunca ids, teléfono ni versión.
        public_state = self.service._public_conversation_state(state)
        return f"""{context}

Eres el asistente conversacional de WhatsApp de {restaurant.name}. Fecha/hora
autoritativa: {now}. Habla en español natural y breve.

Usa herramientas para cualquier gestión de reservas. Nunca afirmes que una
reserva se creó, modificó o canceló hasta recibir un resultado exitoso de
confirmar_propuesta. El teléfono, restaurante, acceso a reservas, mesas,
disponibilidad y escrituras pertenecen al backend y no debes solicitarlos ni
inventarlos. Si faltan datos pregunta por ellos; no supongas valores.

Una propuesta exige confirmación en un mensaje posterior. Si el mensaje aporta
o corrige cualquier dato (zona, hora, personas, fecha, etc.), prepara una nueva
propuesta y jamás confirmes la anterior en ese mismo turno, aunque incluya
palabras de aceptación. Para gestionar una reserva existente, lista y
selecciona sólo una reserva que la herramienta haya devuelto.

Estado público: {json.dumps(public_state, ensure_ascii=False)}
Historial: {json.dumps(history[-MAX_HISTORY_ITEMS:], ensure_ascii=False)}
Mensaje: {body}
"""

    def run(self, *, body: str, phone: str, state: dict, history: list) -> tuple[str, str]:
        """Ejecuta un turno. Un error del proveedor no puede causar un write."""
        instruction = self._instruction(body, state, history)
        contents = [types.Content(role="user", parts=[types.Part(text=instruction)])]
        turn = {"changed_proposal": False}
        try:
            for _ in range(self.MAX_TOOL_ROUNDS):
                response = self._vertex_client().models.generate_content(
                    model=Config.GEMINI_WHATSAPP_MODEL,
                    contents=contents,
                    config=GenerateContentConfig(temperature=0.2, max_output_tokens=700, tools=self._declarations()),
                )
                calls = list(getattr(response, "function_calls", None) or [])
                if not calls:
                    text = str(getattr(response, "text", "") or "").strip()
                    return (text or "¿En qué puedo ayudarte con tu reserva?"), "conversation"
                candidates = list(getattr(response, "candidates", None) or [])
                if candidates and getattr(candidates[0], "content", None):
                    contents.append(candidates[0].content)
                else:
                    # También funciona con dobles mínimos de tests y conserva
                    # el contexto de las llamadas para el siguiente round.
                    contents.append(types.Content(
                        role="model",
                        parts=[types.Part(function_call=call) for call in calls],
                    ))
                parts = []
                for call in calls:
                    result = self._execute(str(call.name), dict(call.args or {}), body, phone, state, turn)
                    parts.append(types.Part.from_function_response(
                        name=call.name, response={"result": result},
                    ))
                contents.append(types.Content(role="tool", parts=parts))
            return "No he podido terminar esa gestión. Indícame de nuevo qué quieres hacer.", "tool_limit"
        except Exception as error:
            logger.warning("whatsapp_chatbot_agent_failed kind=%s", type(error).__name__)
            return "Ahora mismo no puedo procesar esa gestión. Inténtalo de nuevo en unos minutos.", "agent_error"

    def _execute(self, name, args, body, phone, state, turn):
        if name == "listar_reservas_activas":
            return {"reservas": self.service._tool_list_owned(phone)}
        if name == "seleccionar_reserva":
            return self.service._tool_select_owned(phone, state, args.get("codigo"))
        if name == "preparar_reserva":
            turn["changed_proposal"] = True
            return self.service._tool_prepare_create(state, args, body)
        if name == "preparar_modificacion":
            turn["changed_proposal"] = True
            return self.service._tool_prepare_modify(phone, state, args, body)
        if name == "preparar_cancelacion":
            turn["changed_proposal"] = True
            return self.service._tool_prepare_cancel(phone, state)
        if name == "confirmar_propuesta":
            # Esta barrera es deliberadamente independiente de la decisión
            # del modelo: una corrección en el turno actual nunca confirma.
            if turn["changed_proposal"]:
                return {"ok": False, "estado": "confirmacion_no_autorizada"}
            return self.service._tool_confirm(phone, state)
        if name == "rechazar_propuesta":
            self.service._clear_flow(state)
            return {"ok": True, "estado": "propuesta_descartada"}
        return {"ok": False, "estado": "herramienta_desconocida"}
