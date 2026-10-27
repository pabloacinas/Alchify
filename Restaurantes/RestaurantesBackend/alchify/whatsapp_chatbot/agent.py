"""Agente conversacional de WhatsApp con herramientas deterministas.

Gemini interpreta el turno y redacta la respuesta. Esta clase nunca le entrega
identificadores de otras reservas ni le permite escribir en la base de datos:
las herramientas operan sobre el teléfono y restaurante del webhook.
"""
from __future__ import annotations

import json
import logging
import time
from copy import deepcopy
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types
from google.genai.types import GenerateContentConfig, HttpOptions

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt, reservation_request_rule
from alchify.restaurant.runtime import get_restaurant_config
from alchify.pedidos.conversation import declaraciones_pedidos, reglas_pedidos, PEDIDO_TOOLS
from .contracts import MAX_CONTEXT_CHARS, MAX_HISTORY_ITEMS, _greeting

logger = logging.getLogger(__name__)


class WhatsAppConversationAgent:
    """Bucle acotado de tool calling para un único turno de WhatsApp."""

    MAX_TOOL_ROUNDS = 6
    VERTEX_TIMEOUT_MS = 7000
    RETRY_TIMEOUT_MS = 1800
    TURN_BUDGET_SECONDS = 8.0
    MIN_RETRY_TIMEOUT_MS = 1000
    TRANSIENT_STATUS_CODES = frozenset((429, 500, 502, 503, 504))

    def __init__(self, service, client=None):
        self.service = service
        self._client = client
        self._client_is_injected = client is not None

    def _vertex_client(self, *, timeout_ms: int | None = None):
        """Devuelve el cliente normal o uno efímero con deadline de recuperación."""
        timeout_ms = timeout_ms or self.VERTEX_TIMEOUT_MS
        if self._client_is_injected:
            # Los dobles de tests se inyectan como cliente único.
            return self._client
        if timeout_ms == self.VERTEX_TIMEOUT_MS:
            if self._client is None:
                self._client = genai.Client(
                    vertexai=True,
                    project=Config.GCP_PROJECT_ID,
                    location=Config.GEMINI_WHATSAPP_LOCATION,
                    http_options=HttpOptions(api_version="v1", timeout=timeout_ms),
                )
            return self._client
        return genai.Client(
            vertexai=True,
            project=Config.GCP_PROJECT_ID,
            location=Config.GEMINI_WHATSAPP_LOCATION,
            http_options=HttpOptions(api_version="v1", timeout=timeout_ms),
        )

    @staticmethod
    def _provider_status_code(error: Exception) -> int | None:
        """Extrae el estado HTTP sin acoplarse a una versión del SDK de Google."""
        for candidate in (
            getattr(error, "status_code", None),
            getattr(error, "code", None),
            getattr(getattr(error, "response", None), "status_code", None),
        ):
            try:
                return int(candidate)
            except (TypeError, ValueError):
                continue
        return None

    @staticmethod
    def _closed_client_error(error: Exception) -> bool:
        message = str(error).casefold()
        return "client has been closed" in message or "client is closed" in message

    def _generate_with_recovery(self, *, contents, started: float, message_sid: str) -> tuple[object, bool]:
        """Reintenta una sola vez fallos transitorios sin agotar el webhook."""
        request = dict(
            model=Config.GEMINI_WHATSAPP_MODEL,
            contents=contents,
            config=GenerateContentConfig(temperature=0.2, max_output_tokens=700, tools=self._declarations()),
        )
        remaining_ms = int((self.TURN_BUDGET_SECONDS - (time.monotonic() - started)) * 1000)
        if remaining_ms < self.MIN_RETRY_TIMEOUT_MS:
            raise TimeoutError("whatsapp chatbot turn deadline exhausted")
        try:
            attempt_timeout_ms = min(self.VERTEX_TIMEOUT_MS, remaining_ms)
            # Conserva una referencia fuerte al cliente efímero durante la
            # llamada. ``Client.__del__`` cierra httpx; encadenar
            # ``_vertex_client(...).models.generate_content`` podía destruir
            # el cliente antes de que Models enviase la solicitud.
            client = self._vertex_client(timeout_ms=attempt_timeout_ms)
            return client.models.generate_content(**request), False
        except Exception as error:
            status_code = self._provider_status_code(error)
            closed_client = self._closed_client_error(error) and not self._client_is_injected
            remaining_ms = int((self.TURN_BUDGET_SECONDS - (time.monotonic() - started)) * 1000)
            retry_timeout_ms = min(self.RETRY_TIMEOUT_MS, remaining_ms)
            if (
                not closed_client
                and status_code not in self.TRANSIENT_STATUS_CODES
            ) or retry_timeout_ms < self.MIN_RETRY_TIMEOUT_MS:
                raise
            if closed_client:
                self._client = None
            logger.warning(
                "whatsapp_chatbot_agent_retry sid_suffix=%s reason=%s status_code=%s remaining_ms=%d retry_timeout_ms=%d",
                message_sid[-6:] if message_sid else "none",
                "closed_client" if closed_client else "transient_status",
                status_code, remaining_ms, retry_timeout_ms,
            )
            retry_request = dict(request)
            # El cliente de recuperación sólo vive para este intento y tiene un
            # timeout menor que el margen reservado para persistir y responder.
            client = self._vertex_client(timeout_ms=retry_timeout_ms)
            return client.models.generate_content(**retry_request), True

    @staticmethod
    def _declarations():
        empty = {"type": "object", "properties": {}}
        reservation_fields = {
            "nombre": {
                "type": "string",
                "description": "Nombre dicho expresamente por el cliente; omitir si aún no lo ha indicado",
            },
            "fecha": {
                "type": "string",
                "description": "Fecha obtenida de la conversación; omitir si falta",
            },
            "hora": {
                "type": "string",
                "description": "Hora obtenida de la conversación; omitir si falta",
            },
            "personas": {
                "type": "integer",
                "description": "Número de comensales dicho expresamente por el cliente; omitir si falta y nunca estimarlo",
            },
            "ubicacion": {
                "type": "string",
                "description": "Zona elegida expresamente por el cliente; omitir si falta y nunca escoger una por defecto",
            },
            "observaciones": {
                "type": "string",
                "description": "Petición adicional expresada por el cliente; omitir si no existe",
            },
        }
        availability_fields = {
            key: reservation_fields[key]
            for key in ("fecha", "hora", "personas", "ubicacion")
        }
        change_fields = {key: value for key, value in reservation_fields.items()
                         if key not in {"nombre", "observaciones"}}
        return [types.Tool(function_declarations=[
            types.FunctionDeclaration(
                name="comprobar_disponibilidad",
                description=(
                    "Consulta disponibilidad con los datos que el cliente haya indicado. "
                    "Incluye únicamente esos datos: no completes personas, zona, fecha u hora. "
                    "El backend devolverá datos_incompletos cuando falte alguno."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": availability_fields,
                },
            ),
            types.FunctionDeclaration(
                name="listar_reservas_activas",
                description=(
                    "Busca exclusivamente las reservas activas asociadas al teléfono "
                    "del remitente actual. Si el cliente dice un nombre, inclúyelo para "
                    "filtrar; la comparación tolera tildes y puntuación."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": {
                        "nombre": {
                            "type": "string",
                            "description": "Nombre dicho por el cliente; omitir si no lo ha indicado",
                        },
                    },
                },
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
                description="Con una reserva ya seleccionada, incorpora cambios expresados por el cliente, reemplaza cualquier propuesta pendiente, valida y prepara (sin modificar) una nueva propuesta.",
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
            *declaraciones_pedidos(),
        ])]

    def _instruction(self, body, state, history):
        restaurant = get_restaurant_config()
        now = datetime.now(ZoneInfo(restaurant.timezone)).isoformat()
        context = crear_system_prompt(limite_documentos=MAX_CONTEXT_CHARS)
        # La política operativa no puede perderse al truncar documentos largos.
        request_rule = reservation_request_rule("whatsapp")
        if request_rule and request_rule not in context:
            context += f"\n\n{request_rule}"
        orders_rule = reglas_pedidos()
        if orders_rule and orders_rule not in context:
            context += "\n\n" + orders_rule
        # Sólo se expone estado conversacional, nunca ids, teléfono ni versión.
        public_state = self.service._public_conversation_state(state)
        return f"""{context}

Eres el asistente conversacional de WhatsApp de {restaurant.name}. Fecha/hora
autoritativa: {now}. Responde de forma natural, cercana y ágil, con la
extensión que necesite cada consulta. Sé amable, cálido y profesional; evita
ser seco, cortante o excesivamente telegráfico. Responde primero a cualquier
pregunta o comentario del cliente y después continúa con la gestión. No te
presentes ni uses fórmulas como "soy Alchi" o "estaré encantado de ayudarte",
salvo que te pregunten quién eres.

Usa herramientas para cualquier gestión de reservas. Nunca afirmes que una
reserva se creó, modificó o canceló hasta recibir un resultado exitoso de
confirmar_propuesta. El teléfono, restaurante, acceso a reservas, mesas,
disponibilidad y escrituras pertenecen al backend y no debes solicitarlos ni
inventarlos. Si faltan datos pregunta por ellos; no supongas valores ni
preferencias que el cliente no haya indicado.

Una pregunta sobre si hay sitio es sólo una consulta: llama a
comprobar_disponibilidad con exclusivamente los datos que el cliente haya
indicado, aunque falten algunos. La herramienta te dirá qué falta y debes
preguntarlo. Nunca deduzcas el número de personas a partir de la hora, del tipo
de comida ni de ningún valor habitual. El nombre no es necesario para consultar
disponibilidad: no lo preguntes hasta después de comunicar el resultado de la
herramienta (disponibilidad comprobada o solicitud pendiente de revisión) y sólo
si el cliente pide reservar. Consultar disponibilidad nunca significa que el
cliente quiera reservar y no debes preparar una reserva hasta que lo pida
expresamente.

La restricción antelacion_insuficiente significa que no puedes confirmar
automáticamente para esa hora, no que el restaurante esté lleno. Comunica el
motivo y ofrece solo las alternativas verificadas de la herramienta. Si el
cliente insiste, las rechaza o no hay alternativas, indica que contacte
directamente con el restaurante. WhatsApp no transfiere llamadas. Nunca crees
una reserva para la hora bloqueada ni anuncies una confirmación sin éxito.

Una propuesta exige confirmación en un mensaje posterior. Si el mensaje aporta
o corrige cualquier dato (zona, hora, personas, fecha, etc.), prepara una nueva
propuesta y jamás confirmes la anterior en ese mismo turno, aunque incluya
palabras de aceptación. Interpreta la aceptación o el rechazo por el sentido
completo del mensaje: no exijas una palabra, fórmula ni respuesta literal.
Para gestionar una reserva existente, lista y
selecciona sólo una reserva que la herramienta haya devuelto.
Si el estado público ya contiene una reserva seleccionada, úsala directamente:
no vuelvas a pedir nombre, fecha ni código para identificarla.

Una intención nueva sustituye a la propuesta pendiente. Por ejemplo, si el
cliente rechaza una cancelación y a la vez pide modificar esa reserva, prepara
directamente la modificación; no te limites a descartar la propuesta. Si una
herramienta falla, explica brevemente que ha sido un error puntual e invita a
reintentar sin fingir que la operación se completó.
Los bloqueos de negocio, como pedido_cocina_cerrada, no son errores técnicos:
explica su motivo real y detén la toma del pedido. No propongas programarlo,
cambiar de hora ni de modalidad para eludirlos, aunque el cliente insista.

Estado público: {json.dumps(public_state, ensure_ascii=False)}
Historial: {json.dumps(history[-MAX_HISTORY_ITEMS:], ensure_ascii=False)}
Mensaje: {body}
"""

    def run(self, *, body: str, phone: str, state: dict, history: list, message_sid: str = "") -> tuple[str, str]:
        """Ejecuta un turno. Un error del proveedor no puede causar un write."""
        if _greeting(body):
            return "¡Hola! ¿En qué puedo ayudarte?", "greeting"

        started = time.monotonic()
        if state.get("gestion") != "pedido":
            self.service._pin_explicit_reservation_reference(phone, state, body)
        state_before_turn = deepcopy(state)
        instruction = self._instruction(body, state, history)
        contents = [types.Content(role="user", parts=[types.Part(text=instruction)])]
        turn = {"changed_proposal": False, "pedido": state.get("gestion") == "pedido", "message_sid":message_sid}
        try:
            for round_index in range(1, self.MAX_TOOL_ROUNDS + 1):
                round_started = time.monotonic()
                response, recovered = self._generate_with_recovery(
                    contents=contents, started=started, message_sid=message_sid,
                )
                logger.info(
                    "whatsapp_chatbot_agent_round sid_suffix=%s round=%d latency_ms=%d recovered=%s",
                    message_sid[-6:] if message_sid else "none",
                    round_index, int((time.monotonic() - round_started) * 1000), recovered,
                )
                calls = list(getattr(response, "function_calls", None) or [])
                if not calls:
                    text = str(getattr(response, "text", "") or "").strip()
                    logger.info(
                        "whatsapp_chatbot_agent_completed sid_suffix=%s rounds=%d latency_ms=%d",
                        message_sid[-6:], round_index, int((time.monotonic() - started) * 1000),
                    )
                    return (text or "¿En qué puedo ayudarte?"), "pedido_conversacion" if turn["pedido"] else "conversation"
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
                    name = str(call.name)
                    result = self._execute_safely(name, dict(call.args or {}), body, phone, state, turn)
                    # Tras una escritura, el texto autoritativo del backend es
                    # la respuesta final. No arriesgamos otro round de red ni
                    # permitimos que el modelo contradiga el resultado.
                    if name == 'preparar_pedido':
                        if result.get('resumen'):
                            return result['resumen'], 'pedido_propuesta'
                        if result.get('datos_faltantes'):
                            names = {'modalidad':'si lo quieres para recoger o a domicilio', 'lineas':'productos y cantidades', 'nombre':'el nombre del cliente', 'telefono':'el teléfono de contacto', 'forma_pago':'efectivo o tarjeta', 'direccion.via_numero':'calle y número', 'direccion.localidad':'localidad', 'direccion.codigo_postal':'código postal'}
                            return 'Para completar el pedido necesito: ' + ', '.join(names.get(x,x) for x in result['datos_faltantes']) + '.', 'pedido_datos'
                        return str(result.get('respuesta') or 'No he podido preparar el pedido. Revisa los datos.'), 'pedido_error'
                    if name == 'confirmar_pedido' and result.get('respuesta'):
                        return str(result['respuesta']), 'pedido_confirmado' if result.get('exito') else 'pedido_error'
                    if name == "confirmar_propuesta" and result.get("respuesta"):
                        return str(result["respuesta"]), "confirmed"
                    parts.append(types.Part.from_function_response(
                        name=call.name, response={"result": result},
                    ))
                contents.append(types.Content(role="tool", parts=parts))
            state.clear()
            state.update(state_before_turn)
            logger.warning(
                "whatsapp_chatbot_agent_round_limit sid_suffix=%s rounds=%d latency_ms=%d",
                message_sid[-6:] if message_sid else "none", self.MAX_TOOL_ROUNDS, int((time.monotonic() - started) * 1000),
            )
            return "No he podido completar todos los pasos. Dime en una frase qué quieres hacer.", "tool_limit"
        except TimeoutError as error:
            state.clear()
            state.update(state_before_turn)
            logger.warning(
                "whatsapp_chatbot_agent_timeout sid_suffix=%s kind=%s latency_ms=%d",
                message_sid[-6:] if message_sid else "none", type(error).__name__, int((time.monotonic() - started) * 1000),
            )
            return "La respuesta está tardando demasiado. Puedes volver a intentarlo ahora.", "agent_timeout"
        except Exception as error:
            state.clear()
            state.update(state_before_turn)
            kind = type(error).__name__
            status_code = self._provider_status_code(error)
            is_timeout = "timeout" in kind.casefold() or status_code == 504
            intent = "agent_timeout" if is_timeout else "agent_error"
            logger.exception(
                "whatsapp_chatbot_agent_failed sid_suffix=%s kind=%s status_code=%s timeout=%s latency_ms=%d",
                message_sid[-6:] if message_sid else "none", kind, status_code, is_timeout,
                int((time.monotonic() - started) * 1000),
            )
            if is_timeout:
                return "La respuesta está tardando demasiado. Puedes volver a intentarlo ahora.", intent
            return "Ha ocurrido un error puntual. Puedes volver a intentarlo ahora.", intent

    def _execute_safely(self, name, args, body, phone, state, turn):
        """Aísla un fallo de tool y revierte sólo sus cambios parciales."""
        tool_state = deepcopy(state)
        turn_state = dict(turn)
        try:
            pedido_session = getattr(getattr(self.service, 'pedidos', None), 'session', None)
            if name in PEDIDO_TOOLS and pedido_session is not None:
                with pedido_session.begin_nested():
                    return self._execute(name, args, body, phone, state, turn)
            return self._execute(name, args, body, phone, state, turn)
        except Exception as error:
            state.clear()
            state.update(tool_state)
            turn.clear()
            turn.update(turn_state)
            logger.exception(
                "whatsapp_chatbot_agent_tool_failed tool=%s kind=%s",
                name, type(error).__name__,
            )
            return {"ok": False, "estado": "tool_error", "herramienta": name}

    def _execute(self, name, args, body, phone, state, turn):
        if name in PEDIDO_TOOLS:
            turn['pedido'] = True
            if name == 'consultar_carta_pedidos':
                return self.service._pedido_flow(state).consultar()
            if name == 'preparar_pedido':
                turn['changed_proposal'] = True
                return self.service._tool_preparar_pedido(state, args, phone)
            if name == 'confirmar_pedido':
                if turn['changed_proposal']:
                    return {'exito':False,'estado':'pedido_confirmacion_no_autorizada','respuesta':'La corrección requiere un nuevo resumen y otra confirmación.'}
                return self.service._tool_confirmar_pedido(state, phone, turn.get('message_sid',''), args.get('proposal_id'))
            self.service._clear_flow(state, preserve_selection=False)
            return {'exito':True,'estado':'pedido_abandonado'}
        if name in {'preparar_reserva','preparar_modificacion','preparar_cancelacion','listar_reservas_activas','seleccionar_reserva'} and state.get('gestion') == 'pedido':
            self.service._clear_flow(state, preserve_selection=False)
            turn['pedido'] = False
        if name == "comprobar_disponibilidad":
            return self.service._tool_check_availability(args, state)
        if name == "listar_reservas_activas":
            return {"reservas": self.service._tool_list_owned(phone, args.get("nombre"))}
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
