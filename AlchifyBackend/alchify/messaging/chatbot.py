"""Chatbot de WhatsApp: interpretación con Gemini y operaciones deterministas."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone

from google import genai
from google.genai.types import GenerateContentConfig, HttpOptions, ThinkingConfig
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.database.engine import get_db_session
from alchify.database.models import WhatsAppChatSession
from alchify.messaging.service import canal_para_cliente
from alchify.reservations.service import ServicioReservasReal
from alchify.reservations.validators import (
    normalizar_ubicacion,
    validar_fecha_hora_live,
    validar_fecha_live,
    validar_nombre_titular,
    validar_personas,
)
from alchify.restaurant.runtime import get_restaurant_config


logger = logging.getLogger(__name__)
SESSION_TTL = timedelta(minutes=30)
PROPOSAL_TTL = timedelta(minutes=5)
RATE_WINDOW = timedelta(hours=1)
RATE_LIMIT = 30
MAX_BODY_LENGTH = 1000
MAX_HISTORY_ITEMS = 16
MAX_PROCESSED_SIDS = 20
MAX_RESPONSE_LENGTH = 1400
MAX_CONTEXT_CHARS = 30000
_vertex_client = None

INTERPRETATION_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {
            "type": "string",
            "enum": ["faq", "consult", "create", "modify", "cancel", "confirm", "reject", "reset", "unknown"],
        },
        "reservation_code": {"type": ["string", "null"]},
        "name": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"]},
        "time": {"type": ["string", "null"]},
        "people": {"type": ["integer", "null"]},
        "location": {"type": ["string", "null"]},
        "notes": {"type": ["string", "null"], "maxLength": 1000},
        "answer": {"type": ["string", "null"], "maxLength": 700},
    },
    "required": ["intent", "reservation_code", "name", "date", "time", "people", "location", "notes", "answer"],
    "additionalProperties": False,
}


def _interpretation_empty() -> dict:
    return {
        "intent": "unknown",
        "reservation_code": None,
        "name": None,
        "date": None,
        "time": None,
        "people": None,
        "location": None,
        "notes": None,
        "answer": None,
    }


def _parse_interpretation(response) -> dict:
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, dict):
        return parsed
    text = str(getattr(response, "text", "") or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        result = json.loads(text)
        if not isinstance(result, dict):
            raise ValueError("La interpretación no es un objeto JSON")
        return result
    except json.JSONDecodeError:
        # Algunos proxies/modelos envuelven el JSON en texto adicional. Solo
        # aceptamos un objeto completo; nunca intentamos reparar una cadena
        # truncada porque podría alterar una intención o un dato de reserva.
        inicio, fin = text.find("{"), text.rfind("}")
        if inicio >= 0 and fin > inicio:
            result = json.loads(text[inicio : fin + 1])
            if not isinstance(result, dict):
                raise ValueError("La interpretación no es un objeto JSON")
            return result
        raise


def _iso(value) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else (str(value) if value is not None else None)


def _normalizar_telefono(telefono: str) -> str:
    digits = re.sub(r"\D", "", str(telefono or ""))
    return digits[-9:] if len(digits) >= 9 else digits


def _codigo_en(texto: str) -> str | None:
    # Los códigos emitidos por el backend son siempre seis dígitos. Limitar
    # el reconocimiento evita interpretar palabras como "quiero" o "cambia"
    # como identificadores de reserva.
    match = re.search(r"(?<!\d)(\d{6})(?!\d)", str(texto or ""))
    return match.group(1) if match else None


def _codigo_cancelacion_rapida(texto: str) -> str | None:
    match = re.fullmatch(r"\s*(?:CANCELAR|ANULAR)\s+(\d{6})\s*[.!]?\s*", str(texto or ""), re.IGNORECASE)
    return match.group(1) if match else None


def _affirmative(texto: str) -> bool:
    normalized = " ".join(re.sub(r"[^a-záéíóúüñ ]", " ", texto.casefold()).split())
    return normalized in {"si", "sí", "vale", "ok", "confirmo", "confirmar", "de acuerdo", "correcto", "adelante"}


def _negative(texto: str) -> bool:
    normalized = " ".join(re.sub(r"[^a-záéíóúüñ ]", " ", texto.casefold()).split())
    return normalized in {"no", "cancelar", "cancela", "olvidalo", "olvídalo", "atrás", "atras"}


def _greeting(texto: str) -> bool:
    normalized = " ".join(re.sub(r"[^a-záéíóúüñ ]", " ", texto.casefold()).split())
    return normalized in {"hola", "buenas", "buenos días", "buenos dias", "buenas tardes", "buenas noches"}


def _get_vertex_client():
    global _vertex_client
    if _vertex_client is None:
        _vertex_client = genai.Client(
            vertexai=True,
            project=Config.GCP_PROJECT_ID,
            location=Config.GEMINI_WHATSAPP_LOCATION,
            http_options=HttpOptions(api_version="v1", timeout=8000),
        )
    return _vertex_client


class WhatsAppChatbotService:
    def __init__(self, reservation_service=None, interpreter=None):
        self.reservations = reservation_service or ServicioReservasReal()
        self._interpreter = interpreter or self._interpret_with_vertex

    def _interpret_with_vertex(self, body: str, state: dict, history: list) -> dict:
        restaurant = get_restaurant_config()
        prompt = crear_system_prompt()
        if len(prompt) > MAX_CONTEXT_CHARS:
            prompt = (
                prompt[: MAX_CONTEXT_CHARS - 5000]
                + "\n\n[Contexto recortado por límite de tamaño]\n\n"
                + prompt[-5000:]
            )
        instruction = f"""
Eres el intérprete del chatbot de WhatsApp de {restaurant.name}.
Puedes interpretar solicitudes para crear reservas, pero nunca cambiar el nombre o el teléfono de
una reserva existente. Clasifica la petición y extrae únicamente el nombre que el cliente indique
explícitamente, fecha ISO YYYY-MM-DD, hora HH:MM, personas, ubicación, observaciones y código. Nunca extraigas ni
propongas un teléfono: el backend usa de forma segura el número remitente. Para preguntas sobre el
local, responde de forma breve usando exclusivamente el contexto anterior. No afirmes que una
reserva se ha creado, modificado o cancelado: el backend lo hará tras una confirmación independiente.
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
        response = client.models.generate_content(**request)
        logger.info("whatsapp_chatbot_vertex latency_ms=%d", round((time.perf_counter() - started) * 1000))
        try:
            return _parse_interpretation(response)
        except (json.JSONDecodeError, ValueError):
            logger.warning("whatsapp_chatbot_vertex_invalid_json retry=true")
            retry_instruction = (
                f"{instruction}\n\nIMPORTANTE: devuelve exclusivamente un objeto JSON válido, completo y compacto. "
                "No uses markdown ni texto fuera del objeto. Si no sabes la respuesta, usa null."
            )
            retry_request = {**request, "contents": f"{prompt}\n\n{retry_instruction}"}
            try:
                retry_response = client.models.generate_content(**retry_request)
                return _parse_interpretation(retry_response)
            except (json.JSONDecodeError, ValueError):
                logger.error("whatsapp_chatbot_vertex_invalid_json retry=false")
                return _interpretation_empty()

    @staticmethod
    def _location_name(location_id: str) -> str:
        return next(
            (item["nombre"] for item in get_restaurant_config().locations if item["id"] == str(location_id)),
            str(location_id),
        )

    def _reservation_summary(self, reservation: dict, *, include_code=True) -> str:
        code = f", código {reservation['codigo_confirmacion']}" if include_code else ""
        return (
            f"{reservation['fecha']} a las {reservation['hora']}, "
            f"{reservation['personas']} personas en {self._location_name(reservation['ubicacion_id'])}{code}"
        )

    def _owned_reservations(self, phone: str) -> list[dict]:
        return self.reservations.obtener_reservas_activas_por_telefono(phone)

    @staticmethod
    def _select_owned(reservations: list[dict], code: str | None, reservation_id=None) -> dict | None:
        for reservation in reservations:
            if reservation_id is not None and reservation["id"] == reservation_id:
                return reservation
            if code and reservation["codigo_confirmacion"].upper() == code.upper():
                return reservation
        return None

    def _request_selection(self, reservations: list[dict], operation: str, state: dict) -> str:
        state.clear()
        state["mode"] = f"select_{operation}"
        options = "\n".join(f"- {self._reservation_summary(item)}" for item in reservations)
        return f"Tienes varias reservas. Indícame el código de la que quieres gestionar:\n{options}"

    def _prepare_cancel(self, reservation: dict, state: dict) -> str:
        state.clear()
        state.update({
            "mode": "confirm_cancel",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        return f"Voy a cancelar tu reserva del {self._reservation_summary(reservation, include_code=False)}. ¿Confirmas?"

    def _prepare_modify(self, reservation: dict, interpretation: dict, state: dict) -> str:
        changes = dict(state.get("changes") or {})
        field_map = {"date": "fecha", "time": "hora", "people": "personas", "location": "ubicacion"}
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                changes[target] = value

        if not changes:
            state.clear()
            state.update({
                "mode": "collect_modify",
                "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
                "changes": {},
            })
            return "¿Qué quieres cambiar: la fecha, la hora, el número de personas o la ubicación?"

        state.clear()
        state.update({
            "mode": "collect_modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "changes": changes,
        })

        fecha = str(changes.get("fecha") or reservation["fecha"])
        hora = str(changes.get("hora") or reservation["hora"])
        ok_people, people = validar_personas(changes.get("personas", reservation["personas"]))
        if not ok_people:
            return str(people)
        ok_datetime, validated_time = validar_fecha_hora_live(fecha, hora)
        if not ok_datetime:
            return str(validated_time).removeprefix("Error: ")
        location = normalizar_ubicacion(changes.get("ubicacion", reservation["ubicacion_id"]))
        if not location:
            options = ", ".join(item["nombre"] for item in get_restaurant_config().locations)
            return f"Esa ubicación no existe. Puedes elegir: {options}."

        tables = self.reservations.encontrar_combinacion_mesas_disponibles(
            fecha,
            validated_time,
            people,
            exclude_reserva_id=reservation["id"],
            ubicacion_id=location["id"],
        )
        if not tables:
            alternatives = self.reservations.buscar_huecos_alternativos(
                fecha, validated_time, people, ubicacion_id=location["id"]
            )
            suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
            return f"No hay disponibilidad para ese cambio.{suffix} Puedes indicarme otra hora o fecha."

        proposal = {
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"],
            "ubicacion": location["nombre"],
        }
        state.clear()
        state.update({
            "mode": "confirm_modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "proposal": proposal,
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        return (
            f"El cambio quedaría para el {fecha} a las {validated_time}, {people} personas "
            f"en {location['nombre']}. ¿Confirmas?"
        )

    @staticmethod
    def _validation_message(value) -> str:
        return str(value).removeprefix("Error: ")

    def _prepare_create(self, interpretation: dict, state: dict) -> str:
        data = dict(state.get("data") or {}) if state.get("mode") == "collect_create" else {}
        field_map = {
            "name": "nombre",
            "date": "fecha",
            "time": "hora",
            "people": "personas",
            "location": "ubicacion",
            "notes": "observaciones",
        }
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                data[target] = value

        locations = list(get_restaurant_config().locations)
        if "ubicacion" not in data and len(locations) == 1:
            data["ubicacion"] = locations[0]["id"]

        state.clear()
        state.update({"mode": "collect_create", "data": data})

        fecha = str(data.get("fecha") or "").strip()
        if not fecha:
            return "¿Para qué fecha quieres hacer la reserva?"
        ok_date, date_or_error = validar_fecha_live(fecha)
        if not ok_date:
            return self._validation_message(date_or_error)

        hora = str(data.get("hora") or "").strip()
        if not hora:
            return "¿A qué hora quieres reservar?"
        ok_datetime, time_or_error = validar_fecha_hora_live(fecha, hora)
        if not ok_datetime:
            return self._validation_message(time_or_error)
        validated_time = str(time_or_error)
        data["hora"] = validated_time

        if data.get("personas") is None:
            return "¿Para cuántas personas será la reserva?"
        ok_people, people_or_error = validar_personas(data.get("personas"))
        if not ok_people:
            return str(people_or_error)
        people = people_or_error
        data["personas"] = people

        ok_name, name = validar_nombre_titular(data.get("nombre"))
        if not ok_name:
            return "¿A nombre de quién hago la reserva?"
        data["nombre"] = name

        if not data.get("ubicacion"):
            options = ", ".join(item["nombre"] for item in locations)
            return f"¿En qué ubicación quieres reservar? Puedes elegir: {options}."
        location = normalizar_ubicacion(data.get("ubicacion"))
        if not location:
            options = ", ".join(item["nombre"] for item in locations)
            return f"Esa ubicación no existe. Puedes elegir: {options}."
        data["ubicacion"] = location["id"]

        if Config.ALCHIFY_MODE != "basic":
            tables = self.reservations.encontrar_combinacion_mesas_disponibles(
                fecha,
                validated_time,
                people,
                ubicacion_id=location["id"],
            )
            if not tables:
                alternatives = self.reservations.buscar_huecos_alternativos(
                    fecha, validated_time, people, ubicacion_id=location["id"]
                )
                suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
                return f"No hay disponibilidad para esa reserva.{suffix} Puedes indicarme otra hora o fecha."

        proposal = {
            "nombre": name,
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"],
            "ubicacion": location["nombre"],
            "observaciones": data.get("observaciones"),
        }
        state.clear()
        state.update({
            "mode": "confirm_create",
            "proposal": proposal,
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        return (
            f"Voy a crear una reserva a nombre de {name} para el {fecha} a las {validated_time}, "
            f"{people} personas en {location['nombre']}. ¿Confirmas?"
        )

    @staticmethod
    def _proposal_expired(state: dict) -> bool:
        try:
            return datetime.fromisoformat(state["proposal_expires_at"]) <= datetime.now(timezone.utc)
        except (KeyError, TypeError, ValueError):
            return True

    def _confirm_pending(self, state: dict, phone: str) -> str:
        if self._proposal_expired(state):
            mode = state.get("mode")
            state.clear()
            if mode == "confirm_create":
                return "La propuesta de reserva ha caducado. Indícame de nuevo los datos para reservar."
            return "La propuesta ha caducado. Indícame de nuevo qué quieres cambiar."

        mode = state.get("mode")
        if mode == "confirm_create":
            proposal = dict(state.get("proposal") or {})
            ok_name, name = validar_nombre_titular(proposal.get("nombre"))
            ok_people, people = validar_personas(proposal.get("personas"))
            ok_datetime, validated_time = validar_fecha_hora_live(
                proposal.get("fecha"), proposal.get("hora")
            )
            location = normalizar_ubicacion(proposal.get("ubicacion_id"))
            if not (ok_name and ok_people and ok_datetime and location):
                state.clear()
                return "Los datos de la propuesta ya no son válidos. Indícame de nuevo los datos para reservar."

            result = self.reservations.crear_reserva_confirmada(
                proposal["fecha"],
                validated_time,
                people,
                name,
                _normalizar_telefono(phone),
                ubicacion_id=location["id"],
                origen="whatsapp",
                **({"observaciones": proposal["observaciones"]} if proposal.get("observaciones") else {}),
            )
            if result.get("ok"):
                state.clear()
                if result.get("pendiente") or Config.ALCHIFY_MODE == "basic":
                    seguimiento = (
                        " Recibirás la decisión por el canal configurado cuando la revisen."
                        if canal_para_cliente()
                        else " El restaurante debe revisarla antes de que sea una reserva."
                    )
                    return (
                        "He enviado tu solicitud al equipo del restaurante. "
                        f"Todavía no está confirmada.{seguimiento}"
                    )
                return (
                    f"Tu reserva está confirmada a nombre de {name}.\n"
                    f"Fecha: {result.get('fecha', proposal['fecha'])}\n"
                    f"Hora: {result.get('hora', validated_time)}\n"
                    f"Número de personas: {result.get('personas', people)}\n"
                    f"Ubicación: {location['nombre']}\n"
                    f"Código de reserva: {result['codigo_confirmacion']}"
                )
            if result.get("reason") == "sin_disponibilidad":
                alternatives = list(result.get("alternativas") or [])
                data = {
                    "nombre": name,
                    "fecha": proposal["fecha"],
                    "hora": validated_time,
                    "personas": people,
                    "ubicacion": location["id"],
                    "observaciones": proposal.get("observaciones"),
                }
                state.clear()
                state.update({"mode": "collect_create", "data": data})
                suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
                return f"La disponibilidad acaba de cambiar y no he creado la reserva.{suffix} Indícame otra hora o fecha."
            state.clear()
            return "No he podido crear la reserva. No se ha realizado ningún cargo ni reserva; inténtalo de nuevo o llámanos."

        reservations = self._owned_reservations(phone)
        reservation = self._select_owned(reservations, None, state.get("reservation_id"))
        if not reservation:
            state.clear()
            return "La reserva ya no está disponible o ha cambiado. Consulta de nuevo antes de continuar."

        if mode == "confirm_cancel":
            result = self.reservations.cancelar_reserva(
                reservation["id"], origen="whatsapp", version_esperada=state.get("reservation_version")
            )
            state.clear()
            if result == "cancelada":
                return "Tu reserva ha sido cancelada correctamente. Gracias por avisarnos."
            if result == "reserva_cambiada":
                return "La reserva cambió mientras la gestionábamos. Consulta sus datos antes de intentarlo de nuevo."
            return "No he podido cancelar la reserva. Llámanos para que podamos ayudarte."

        proposal = dict(state.get("proposal") or {})
        result = self.reservations.modificar_reserva_confirmada(
            reservation["id"],
            proposal.get("fecha"),
            proposal.get("hora"),
            proposal.get("personas"),
            None,
            nueva_ubicacion=proposal.get("ubicacion_id"),
            origen="whatsapp",
            version_esperada=state.get("reservation_version"),
        )
        state.clear()
        if result.get("ok"):
            return (
                "Tu reserva se ha modificado correctamente. "
                f"El nuevo código de reserva es {result['codigo_confirmacion']}."
            )
        if result.get("reason") == "reserva_cambiada":
            return "La reserva cambió mientras la gestionábamos. Consulta sus datos antes de intentarlo de nuevo."
        if result.get("reason") == "sin_disponibilidad":
            return "La disponibilidad acaba de cambiar y no he podido aplicar la modificación. Prueba con otra hora."
        return "No he podido modificar la reserva. Llámanos para que podamos ayudarte."

    def _process(self, body: str, phone: str, state: dict, history: list) -> tuple[str, str]:
        # Conserva el comando histórico como atajo inmediato. Al ejecutarse
        # dentro de process_message también queda protegido por MessageSid.
        fast_cancel_code = _codigo_cancelacion_rapida(body)
        if fast_cancel_code:
            if Config.ALCHIFY_MODE == "basic":
                return "Para consultar, modificar o cancelar una reserva, contacta directamente con el equipo del restaurante.", "unsupported_basic"
            reservation = self._select_owned(self._owned_reservations(phone), fast_cancel_code)
            state.clear()
            if not reservation:
                return "Ese código no corresponde a una reserva activa de este número.", "fast_cancel"
            result = self.reservations.cancelar_reserva(reservation["id"], origen="whatsapp")
            if result in {"cancelada", True}:
                return "Tu reserva ha sido cancelada correctamente. Gracias por avisarnos.", "fast_cancel"
            if result == "ya_cancelada":
                return "Esa reserva ya estaba cancelada.", "fast_cancel"
            return "No he podido cancelar la reserva. Llámanos para que podamos ayudarte.", "fast_cancel"

        mode = state.get("mode", "idle")
        if mode == "idle" and _greeting(body):
            if Config.ALCHIFY_MODE == "basic":
                return (
                    "¡Hola! Puedo ayudarte a enviar una solicitud de reserva y responder preguntas sobre el local. "
                    "¿Qué necesitas?"
                ), "greeting"
            return (
                "¡Hola! Puedo ayudarte a crear, consultar, modificar o cancelar una reserva, "
                "y también responder preguntas sobre el local. ¿Qué necesitas?"
            ), "greeting"
        if mode == "collect_create" and _negative(body):
            state.clear()
            return "De acuerdo, no crearé ninguna reserva.", "reject"
        if mode in {"confirm_create", "confirm_modify", "confirm_cancel"}:
            if _affirmative(body):
                return self._confirm_pending(state, phone), "confirm"
            if _negative(body):
                state.clear()
                if mode == "confirm_create":
                    return "De acuerdo, no crearé ninguna reserva.", "reject"
                return "De acuerdo, no haré ningún cambio en tu reserva.", "reject"

        interpretation = self._interpreter(body, state, history)
        intent = str(interpretation.get("intent") or "unknown")
        code = str(interpretation.get("reservation_code") or _codigo_en(body) or "").upper() or None

        if mode == "collect_create" and intent in {"reject", "cancel"}:
            state.clear()
            return "De acuerdo, no crearé ninguna reserva.", "reject"

        if mode in {"confirm_create", "confirm_modify", "confirm_cancel"}:
            if intent == "confirm":
                return self._confirm_pending(state, phone), intent
            if intent == "reject":
                state.clear()
                if mode == "confirm_create":
                    return "De acuerdo, no crearé ninguna reserva.", intent
                return "De acuerdo, no haré ningún cambio en tu reserva.", intent
            if mode == "confirm_create" and intent == "cancel":
                state.clear()
                return "De acuerdo, no crearé ninguna reserva.", "reject"

        if intent == "reset":
            state.clear()
            return "De acuerdo. ¿Quieres crear, consultar, modificar o cancelar una reserva, o preguntar algo del local?", intent
        if intent == "faq":
            answer = str(interpretation.get("answer") or "No dispongo de esa información.").strip()
            return answer[:MAX_RESPONSE_LENGTH], intent

        if Config.ALCHIFY_MODE == "basic" and intent in {"consult", "modify", "cancel"}:
            state.clear()
            return (
                "Para consultar, modificar o cancelar una reserva, contacta directamente con el equipo del restaurante. "
                "Sí puedo ayudarte a enviar una nueva solicitud."
            ), intent

        if mode.startswith("select_"):
            intent = mode.removeprefix("select_")
        elif mode == "collect_create" and intent not in {"faq", "reset"}:
            intent = "create"
        elif mode == "collect_modify" and intent not in {"faq", "reset"}:
            intent = "modify"

        if intent == "create":
            return self._prepare_create(interpretation, state), intent

        reservations = self._owned_reservations(phone)
        if not reservations:
            state.clear()
            if intent == "consult":
                return "No encuentro ninguna reserva activa asociada a este número. Si quieres, puedo ayudarte a crear una.", intent
            if intent in {"modify", "cancel"}:
                return "No encuentro ninguna reserva activa asociada a este número. Si quieres, puedo ayudarte a crear una.", intent

        if intent == "consult":
            state.clear()
            return "Tus reservas activas son:\n" + "\n".join(
                f"- {self._reservation_summary(item)}" for item in reservations
            ), intent

        if intent not in {"modify", "cancel"}:
            return (
                "Puedo informarte sobre el local y ayudarte a crear, consultar, modificar o cancelar una reserva. "
                "¿Qué necesitas?"
            ), "unknown"

        reservation = self._select_owned(reservations, code, state.get("reservation_id"))
        if code and reservation is None:
            return "Ese código no corresponde a una reserva activa de este número.", intent
        if reservation is None and len(reservations) > 1:
            return self._request_selection(reservations, intent, state), intent
        reservation = reservation or reservations[0]

        if intent == "cancel":
            return self._prepare_cancel(reservation, state), intent
        return self._prepare_modify(reservation, interpretation, state), intent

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
        with get_db_session() as session:
            session.execute(delete(WhatsAppChatSession).where(
                WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                WhatsAppChatSession.expires_at < now - timedelta(days=1),
            ))
            session.execute(
                insert(WhatsAppChatSession)
                .values(
                    restaurant_id=Config.RESTAURANT_ID,
                    phone_normalized=normalized_phone,
                    expires_at=now + SESSION_TTL,
                )
                .on_conflict_do_nothing(index_elements=["restaurant_id", "phone_normalized"])
            )
            chat = session.execute(
                select(WhatsAppChatSession)
                .where(
                    WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
                    WhatsAppChatSession.phone_normalized == normalized_phone,
                )
                .with_for_update()
            ).scalar_one()

            processed = list(chat.processed_message_sids or [])
            if message_sid and message_sid in processed:
                return {"response": chat.last_response or "", "duplicate": True}

            if chat.expires_at <= now:
                chat.state = {}
                chat.history = []
                chat.rate_window_started_at = now
                chat.rate_message_count = 0
            if chat.rate_window_started_at <= now - RATE_WINDOW:
                chat.rate_window_started_at = now
                chat.rate_message_count = 0
            chat.rate_message_count += 1
            if chat.rate_message_count > RATE_LIMIT:
                response = "Has enviado demasiados mensajes seguidos. Inténtalo de nuevo más tarde."
                intent = "rate_limited"
            else:
                state = dict(chat.state or {})
                history = list(chat.history or [])
                response, intent = self._process(body, phone, state, history)
                chat.state = state
                history.extend(({"role": "user", "content": body}, {"role": "assistant", "content": response}))
                chat.history = history[-MAX_HISTORY_ITEMS:]

            if message_sid:
                processed.append(message_sid)
                chat.processed_message_sids = processed[-MAX_PROCESSED_SIDS:]
            chat.last_response = response[:MAX_RESPONSE_LENGTH]
            chat.expires_at = now + SESSION_TTL
            logger.info(
                "whatsapp_chatbot_message restaurant_id=%s phone_suffix=%s intent=%s",
                Config.RESTAURANT_ID,
                normalized_phone[-3:],
                intent,
            )
            return {"response": chat.last_response, "duplicate": False, "intent": intent}
