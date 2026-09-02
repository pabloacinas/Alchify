"""Chatbot de WhatsApp: interpretación con Gemini y operaciones deterministas."""

from __future__ import annotations

import json
import logging
import re
import secrets
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from google import genai
from google.genai.types import GenerateContentConfig, HttpOptions, ThinkingConfig
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.database.engine import get_db_session
from alchify.database.models import WhatsAppChatSession
from alchify.database.repository import PostgresRepository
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
SESSION_TTL = timedelta(hours=24)
REFERENCE_TTL = timedelta(days=7)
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
        "intent_explicit": {"type": "boolean"},
        "reservation_code": {"type": ["string", "null"]},
        "reservation_reference": {
            "type": ["object", "null"],
            "properties": {
                "code": {"type": ["string", "null"]},
                "date": {"type": ["string", "null"]},
                "time": {"type": ["string", "null"]},
                "ordinal": {"type": ["integer", "null"], "minimum": 1},
                "selected": {"type": "boolean"},
            },
            "required": ["code", "date", "time", "ordinal", "selected"],
            "additionalProperties": False,
        },
        "name": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"]},
        "time": {"type": ["string", "null"]},
        "time_meridiem": {"type": ["string", "null"], "enum": ["am", "pm", None]},
        "people": {"type": ["integer", "null"]},
        "location": {"type": ["string", "null"]},
        "notes": {"type": ["string", "null"], "maxLength": 1000},
        "answer": {"type": ["string", "null"], "maxLength": 700},
        "ambiguous_fields": {
            "type": "array",
            "items": {"type": "string", "enum": ["reservation_code", "name", "date", "time", "people", "location", "notes"]},
        },
        "slot_evidence": {
            "type": "object",
            "properties": {
                "name": {"type": ["string", "null"]},
                "date": {"type": ["string", "null"]},
                "time": {"type": ["string", "null"]},
                "people": {"type": ["string", "null"]},
                "location": {"type": ["string", "null"]},
                "notes": {"type": ["string", "null"]},
            },
            "required": ["name", "date", "time", "people", "location", "notes"],
            "additionalProperties": False,
        },
    },
    "required": ["intent", "intent_explicit", "reservation_code", "reservation_reference", "name", "date", "time", "time_meridiem", "people", "location", "notes", "answer", "ambiguous_fields", "slot_evidence"],
    "additionalProperties": False,
}


def _interpretation_empty() -> dict:
    return {
        "intent": "unknown",
        "intent_explicit": False,
        "reservation_code": None,
        "reservation_reference": None,
        "name": None,
        "date": None,
        "time": None,
        "time_meridiem": None,
        "people": None,
        "location": None,
        "notes": None,
        "answer": None,
        "ambiguous_fields": [],
        "slot_evidence": {key: None for key in ("name", "date", "time", "people", "location", "notes")},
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
    return normalized in {"no", "olvidalo", "olvídalo", "atrás", "atras"}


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
            # Dos intentos caben en el presupuesto de 12 s del webhook.
            http_options=HttpOptions(api_version="v1", timeout=4000),
        )
    return _vertex_client


class WhatsAppChatbotService:
    def __init__(self, reservation_service=None, interpreter=None):
        self._reservations = reservation_service or ServicioReservasReal()
        self._transactional_reservations = ContextVar(
            f"whatsapp_reservations_{id(self)}", default=None
        )
        self._interpreter = interpreter or self._interpret_with_vertex

    @property
    def reservations(self):
        return self._transactional_reservations.get() or self._reservations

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
            except Exception as error:
                logger.warning("whatsapp_chatbot_vertex_retry_failed kind=%s", type(error).__name__)
                return _interpretation_empty()

    def _interpret_for_turn(self, body: str, state: dict, history: list) -> dict:
        """Evita red para comandos cuyo significado ya es determinista."""
        mode = str(state.get("mode") or "idle")
        if _codigo_cancelacion_rapida(body) or (mode == "idle" and _greeting(body)):
            return _interpretation_empty()
        if mode.startswith("confirm_") and (_affirmative(body) or _negative(body)):
            return _interpretation_empty()
        return self._interpreter(body, state, history)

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

    def _reservation_detail(self, reservation: dict) -> str:
        owner = str(reservation.get("nombre") or reservation.get("nombre_cliente") or "").strip()
        prefix = f"a nombre de {owner}, " if owner else ""
        return f"La reserva está {prefix}para {self._reservation_summary(reservation)}."

    def _owned_reservations(self, phone: str) -> list[dict]:
        pure_query = getattr(self.reservations, "consultar_reservas_activas_por_telefono", None)
        if callable(pure_query):
            return pure_query(phone)
        return self.reservations.obtener_reservas_activas_por_telefono(phone)

    @staticmethod
    def _meridiem_from_body(body: str) -> str | None:
        """Prueba textual de AM/PM: nunca se sustituye por una inferencia."""
        match = re.search(r"\b(?:[0-9]{1,2}(?::[0-9]{2})?\s*)?(a\.?m\.?|p\.?m\.?)\b", body, re.I)
        if not match:
            return None
        return "am" if match.group(1).casefold().startswith("a") else "pm"

    @staticmethod
    def _validated_reference(body: str, reference: dict | None) -> dict:
        """Descarta atributos de referencia sin anclaje en el turno actual."""
        result = dict(reference or {})
        text = str(body or "").casefold()
        explicit_code = _codigo_en(body)
        if result.get("code") and str(result["code"]) != str(explicit_code or ""):
            result["code"] = None

        reference_time = str(result.get("time") or "")
        if reference_time:
            try:
                ref_hour = int(reference_time.split(":", 1)[0])
            except (TypeError, ValueError):
                result["time"] = None
            else:
                mentioned_hours = {
                    int(value)
                    for value in (
                        re.findall(r"\b(?:a\s+)?las?\s+([0-2]?\d)\b", text)
                        + re.findall(r"\b([0-2]?\d)(?::[0-5]\d|\s*(?:a\.?m\.?|p\.?m\.?))\b", text)
                    )
                }
                equivalent_hours = {ref_hour, ref_hour % 12 or 12}
                if not mentioned_hours.intersection(equivalent_hours):
                    result["time"] = None

        if result.get("date") and not (
            re.search(r"\b(?:hoy|mañana)\b", text)
            or re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
            or re.search(r"\b\d{1,2}\s+de\s+[a-záéíóúñ]+\b", text)
        ):
            result["date"] = None
        return result

    def _remember_selected(self, state: dict, reservation: dict) -> None:
        state["selected_reservation"] = {
            "id": reservation["id"],
            "code": reservation["codigo_confirmacion"],
            "version": _iso(reservation.get("actualizado_en")),
            "expires_at": (datetime.now(timezone.utc) + REFERENCE_TTL).isoformat(),
        }
        # Claves de compatibilidad de propuestas ya persistidas.
        state["reservation_id"] = reservation["id"]
        state["reservation_version"] = _iso(reservation.get("actualizado_en"))

    @staticmethod
    def _clear_flow(state: dict, *, preserve_selection: bool = True) -> None:
        kept = {"_turn_index": state["_turn_index"]} if "_turn_index" in state else {}
        if preserve_selection:
            for key in ("selected_reservation", "reservation_id", "reservation_version"):
                if key in state:
                    kept[key] = state[key]
        state.clear()
        state.update(kept)

    def _selected_owned(self, reservations: list[dict], state: dict) -> dict | None:
        selected = dict(state.get("selected_reservation") or {})
        try:
            if datetime.fromisoformat(selected["expires_at"]) <= datetime.now(timezone.utc):
                return None
        except (KeyError, TypeError, ValueError):
            return self._select_owned(reservations, None, state.get("reservation_id"))
        return self._select_owned(reservations, selected.get("code"), selected.get("id"))

    def _resolve_reservation(
        self,
        reservations: list[dict],
        code: str | None,
        state: dict,
        body: str = "",
        reference: dict | None = None,
    ) -> dict | None:
        """Único resolvedor para consultar, modificar y cancelar.

        Un código es autoritativo; sin código sólo se reutiliza una referencia
        viva e inequívoca. Nunca se elige una de varias reservas por orden.
        """
        reference = dict(reference or {})
        code = str(reference.get("code") or code or "").upper() or None
        if code:
            return self._select_owned(reservations, code)
        text = str(body or "").casefold()
        ordinals = {
            "primera": 0, "primero": 0, "segunda": 1, "segundo": 1,
            "tercera": 2, "tercero": 2, "cuarta": 3, "cuarto": 3,
        }
        ordinal = next((position for word, position in ordinals.items() if re.search(rf"\b{word}\b", text)), None)
        if reference.get("ordinal") is not None:
            ordinal = int(reference["ordinal"]) - 1
        numeric = re.search(r"\b([1-9])(?:ª|º|a|o)\b", text)
        if numeric:
            ordinal = int(numeric.group(1)) - 1
        if ordinal is not None:
            return reservations[ordinal] if 0 <= ordinal < len(reservations) else None

        candidates = list(reservations)
        has_explicit_reference = False
        reference_date = str(reference.get("date") or "")
        mentions_today = bool(re.search(r"\bhoy\b", text))
        if reference_date or mentions_today:
            today = (
                datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE)).date().isoformat()
                if mentions_today else reference_date
            )
            candidates = [item for item in candidates if str(item.get("fecha")) == today]
            has_explicit_reference = True
        time_match = re.search(r"\b(?:a\s+)?las\s+([01]?\d|2[0-3])(?::([0-5]\d))?\b", text)
        reference_time = str(reference.get("time") or "")
        if reference_time and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", reference_time):
            time_match = None
            candidates = [item for item in candidates if str(item.get("hora")) == reference_time]
            has_explicit_reference = True
        if time_match:
            hour, minute = int(time_match.group(1)), time_match.group(2) or "00"
            possible_hours = {hour}
            if hour <= 11 and not self._meridiem_from_body(body):
                possible_hours.add(hour + 12)
            candidates = [
                item for item in candidates
                if str(item.get("hora")) in {f"{candidate:02d}:{minute}" for candidate in possible_hours}
            ]
            has_explicit_reference = True
        if has_explicit_reference:
            return candidates[0] if len(candidates) == 1 else None

        selected = self._selected_owned(reservations, state)
        if selected:
            return selected
        return reservations[0] if len(reservations) == 1 else None

    @staticmethod
    def _select_owned(reservations: list[dict], code: str | None, reservation_id=None) -> dict | None:
        for reservation in reservations:
            if reservation_id is not None and reservation["id"] == reservation_id:
                return reservation
            if code and reservation["codigo_confirmacion"].upper() == code.upper():
                return reservation
        return None

    def _prepare_cancel(self, reservation: dict, state: dict) -> str:
        self._clear_flow(state)
        state.update({
            "mode": "confirm_cancel",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "proposal": {
                "id": secrets.token_urlsafe(12),
                "operation": "cancel",
                "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
            },
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        return f"Voy a cancelar tu reserva del {self._reservation_summary(reservation, include_code=False)}. ¿Confirmas?"

    def _prepare_modify(self, reservation: dict, interpretation: dict, state: dict) -> str:
        changes = dict(state.get("changes") or {})
        slot_meta = dict(state.get("slot_meta") or {})
        evidence = dict(interpretation.get("slot_evidence") or {})
        field_map = {"date": "fecha", "time": "hora", "people": "personas", "location": "ubicacion"}
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                changes[target] = value
                slot_meta[target] = {
                    "raw": evidence.get(source),
                    "turn": state.get("_turn_index"),
                    "explicit": bool(evidence.get(source)),
                }

        if not changes:
            self._clear_flow(state)
            state.update({
                "mode": "collect_modify",
                "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
                "changes": {},
                "slot_meta": slot_meta,
            })
            return "¿Qué quieres cambiar: la fecha, la hora, el número de personas o la ubicación?"

        self._clear_flow(state)
        state.update({
            "mode": "collect_modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "changes": changes,
            "slot_meta": slot_meta,
        })

        fecha = str(changes.get("fecha") or reservation["fecha"])
        hora = str(changes.get("hora") or reservation["hora"])
        ok_people, people = validar_personas(changes.get("personas", reservation["personas"]))
        if not ok_people:
            return str(people)
        ok_datetime, validated_time = self._validate_datetime(fecha, hora, interpretation.get("time_meridiem"))
        if not ok_datetime:
            return self._validation_message(validated_time)
        location = normalizar_ubicacion(changes.get("ubicacion", reservation["ubicacion_id"]))
        if not location:
            options = ", ".join(item["nombre"] for item in get_restaurant_config().locations)
            return f"Esa ubicación no existe. Puedes elegir: {options}."

        if (
            fecha == str(reservation["fecha"])
            and validated_time == str(reservation["hora"])
            and people == reservation["personas"]
            and str(location["id"]) == str(reservation["ubicacion_id"])
        ):
            return "Esos son ya los datos actuales de la reserva. ¿Qué dato quieres cambiar?"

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
            "id": secrets.token_urlsafe(12),
            "operation": "modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"],
            "ubicacion": location["nombre"],
        }
        self._clear_flow(state)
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
        # Los mensajes de dominio pueden provenir de adaptadores antiguos.
        # No dejar que instrucciones internas o trazas lleguen a WhatsApp.
        message = str(value).removeprefix("Error: ")
        forbidden = ("consulta tu contexto", "llm", "prompt", "stack", "traceback", "variable")
        if any(token in message.casefold() for token in forbidden):
            return "No puedo usar esos datos para la reserva. Indícame otra fecha u hora."
        return message

    @classmethod
    def _safe_user_text(cls, value, fallback="No dispongo de esa información.") -> str:
        message = str(value or "").strip()[:MAX_RESPONSE_LENGTH]
        forbidden = ("consulta tu contexto", "system prompt", "developer message", "traceback", "stack trace")
        return fallback if not message or any(token in message.casefold() for token in forbidden) else message

    @staticmethod
    def _validate_datetime(fecha, hora, meridiem=None):
        """Compatibilidad con dobles antiguos y evidencia AM/PM en producción."""
        if meridiem:
            return validar_fecha_hora_live(fecha, hora, explicit_meridiem=meridiem)
        return validar_fecha_hora_live(fecha, hora)

    def _prepare_create(self, interpretation: dict, state: dict) -> str:
        data = dict(state.get("data") or {}) if state.get("mode") == "collect_create" else {}
        slot_meta = dict(state.get("slot_meta") or {}) if state.get("mode") == "collect_create" else {}
        evidence = dict(interpretation.get("slot_evidence") or {})
        field_map = {
            "name": "nombre",
            "date": "fecha",
            "time": "hora",
            "time_meridiem": "time_meridiem",
            "people": "personas",
            "location": "ubicacion",
            "notes": "observaciones",
        }
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                data[target] = value
                if source != "time_meridiem":
                    slot_meta[target] = {
                        "raw": evidence.get(source),
                        "turn": state.get("_turn_index"),
                        "explicit": bool(evidence.get(source)),
                    }

        locations = list(get_restaurant_config().locations)
        if "ubicacion" not in data and len(locations) == 1:
            data["ubicacion"] = locations[0]["id"]

        turn_index = state.get("_turn_index")
        state.clear()
        state.update({"mode": "collect_create", "data": data, "slot_meta": slot_meta})
        if turn_index is not None:
            state["_turn_index"] = turn_index

        fecha = str(data.get("fecha") or "").strip()
        if not fecha:
            return "¿Para qué fecha quieres hacer la reserva?"
        ok_date, date_or_error = validar_fecha_live(fecha)
        if not ok_date:
            return self._validation_message(date_or_error)

        hora = str(data.get("hora") or "").strip()
        if not hora:
            return "¿A qué hora quieres reservar?"
        ok_datetime, time_or_error = self._validate_datetime(
            fecha, hora, data.get("time_meridiem") or interpretation.get("time_meridiem")
        )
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
            "id": secrets.token_urlsafe(12),
            "operation": "create",
            "nombre": name,
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"],
            "ubicacion": location["nombre"],
            "observaciones": data.get("observaciones"),
        }
        self._clear_flow(state, preserve_selection=False)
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

    def _pending_proposal_summary(self, state: dict) -> str:
        proposal = dict(state.get("proposal") or {})
        operation = proposal.get("operation")
        if operation == "create":
            return (
                f"La propuesta es crearla para el {proposal.get('fecha')} a las {proposal.get('hora')}, "
                f"{proposal.get('personas')} personas en {proposal.get('ubicacion')}. ¿Confirmas?"
            )
        if operation == "modify":
            return (
                f"La propuesta cambia la reserva al {proposal.get('fecha')} a las {proposal.get('hora')}, "
                f"{proposal.get('personas')} personas en {proposal.get('ubicacion')}. ¿Confirmas?"
            )
        if operation == "cancel":
            return "La propuesta es cancelar la reserva seleccionada. ¿Confirmas?"
        return "Necesito un sí o un no claro para la propuesta pendiente."

    def _confirm_pending(self, state: dict, phone: str) -> str:
        if self._proposal_expired(state):
            mode = state.get("mode")
            self._clear_flow(state)
            if mode == "confirm_create":
                return "La propuesta de reserva ha caducado. Indícame de nuevo los datos para reservar."
            return "La propuesta ha caducado. La reserva sigue seleccionada; indícame de nuevo qué quieres hacer."

        mode = state.get("mode")
        proposal = dict(state.get("proposal") or {})
        expected_operation = {
            "confirm_create": "create",
            "confirm_modify": "modify",
            "confirm_cancel": "cancel",
        }.get(mode)
        if not expected_operation or proposal.get("operation") != expected_operation:
            self._clear_flow(state)
            return "La propuesta ya no es válida. Volvamos a preparar la operación antes de confirmarla."
        if expected_operation in {"modify", "cancel"} and (
            proposal.get("reservation_id") != state.get("reservation_id")
            or proposal.get("reservation_version") != state.get("reservation_version")
        ):
            self._clear_flow(state)
            return "La propuesta ya no corresponde exactamente a esa reserva. Consulta sus datos antes de continuar."
        if mode == "confirm_create":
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
                reservation["id"], origen="whatsapp", version_esperada=proposal.get("reservation_version")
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
            version_esperada=proposal.get("reservation_version"),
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

    def _process(self, body: str, phone: str, state: dict, history: list, interpretation: dict | None = None) -> tuple[str, str]:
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
            self._clear_flow(state)
            return "De acuerdo, no crearé ninguna reserva.", "reject"
        if mode in {"confirm_create", "confirm_modify", "confirm_cancel"}:
            if _affirmative(body):
                return self._confirm_pending(state, phone), "confirm"
            if _negative(body):
                self._clear_flow(state)
                if mode == "confirm_create":
                    return "De acuerdo, no crearé ninguna reserva.", "reject"
                return "De acuerdo, no haré ningún cambio en tu reserva.", "reject"

        if interpretation is None:
            interpretation = self._interpreter(body, state, history)
        intent = str(interpretation.get("intent") or "unknown")
        evidence = interpretation.get("slot_evidence")
        if isinstance(evidence, dict):
            for field in ("name", "date", "time", "people", "location", "notes"):
                if interpretation.get(field) is not None and not evidence.get(field):
                    interpretation[field] = None
            raw_date = str(evidence.get("date") or "").casefold()
            local_date = datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE)).date()
            if re.search(r"\bhoy\b", raw_date):
                interpretation["date"] = local_date.isoformat()
            elif re.search(r"\bmañana\b", raw_date):
                interpretation["date"] = (local_date + timedelta(days=1)).isoformat()
        for ambiguous_field in interpretation.get("ambiguous_fields") or []:
            if ambiguous_field in interpretation:
                interpretation[ambiguous_field] = None
        reference = self._validated_reference(body, interpretation.get("reservation_reference"))
        code_candidate = str(
            interpretation.get("reservation_code") or reference.get("code") or _codigo_en(body) or ""
        ).upper()
        code = code_candidate if code_candidate and code_candidate.casefold() in body.casefold() else None
        interpretation["time_meridiem"] = (
            interpretation.get("time_meridiem") or self._meridiem_from_body(body)
        )

        if mode == "collect_create" and intent == "reject":
            self._clear_flow(state)
            return "De acuerdo, no crearé ninguna reserva.", "reject"

        if mode in {"collect_modify", "select_reservation"} and intent == "reject":
            self._clear_flow(state)
            return "De acuerdo, dejo esa gestión pendiente.", "reject"

        if mode in {"confirm_create", "confirm_modify", "confirm_cancel"}:
            if intent == "confirm":
                return self._confirm_pending(state, phone), intent
            if intent == "reject":
                self._clear_flow(state)
                if mode == "confirm_create":
                    return "De acuerdo, no crearé ninguna reserva.", intent
                return "De acuerdo, no haré ningún cambio en tu reserva.", intent
            if intent == "unknown":
                return self._pending_proposal_summary(state), "proposal_info"

        if intent == "reset":
            state.clear()
            return "De acuerdo. ¿Quieres crear, consultar, modificar o cancelar una reserva, o preguntar algo del local?", intent
        if intent == "faq":
            return self._safe_user_text(interpretation.get("answer")), intent

        if Config.ALCHIFY_MODE == "basic" and intent in {"consult", "modify", "cancel"}:
            state.clear()
            return (
                "Para consultar, modificar o cancelar una reserva, contacta directamente con el equipo del restaurante. "
                "Sí puedo ayudarte a enviar una nueva solicitud."
            ), intent

        # Política de interrupciones: una acción explícita reemplaza el flujo
        # pendiente. FAQ sólo lo suspende (se devolvió antes); unknown continúa
        # la recogida únicamente cuando el usuario está aportando un slot.
        explicit_actions = {"create", "consult", "modify", "cancel"}
        intent_is_explicit = bool(interpretation.get("intent_explicit", intent in explicit_actions))
        if intent not in explicit_actions or not intent_is_explicit:
            if mode == "collect_create":
                intent = "create"
            elif mode == "collect_modify":
                intent = "modify"
            elif mode == "select_reservation":
                intent = str(state.get("pending_operation") or "unknown")
            elif not intent_is_explicit:
                intent = "unknown"

        if intent == "create":
            return self._prepare_create(interpretation, state), intent

        reservations = self._owned_reservations(phone)
        if not reservations:
            state.clear()
            if intent == "consult":
                return "No encuentro ninguna reserva activa asociada a este número. Si quieres, puedo ayudarte a crear una.", intent
            if intent in {"modify", "cancel"}:
                return "No encuentro ninguna reserva activa asociada a este número. Si quieres, puedo ayudarte a crear una.", intent

        if intent not in {"modify", "cancel"}:
            if intent != "consult":
                return (
                    "Puedo informarte sobre el local y ayudarte a crear, consultar, modificar o cancelar una reserva. "
                    "¿Qué necesitas?"
                ), "unknown"

        reservation = self._resolve_reservation(
            reservations, code, state, body, reference
        )
        if code and reservation is None:
            return "Ese código no corresponde a una reserva activa de este número.", intent
        if reservation is None and len(reservations) > 1:
            state["mode"] = "select_reservation"
            state["pending_operation"] = intent
            options = "\n".join(f"- {self._reservation_summary(item)}" for item in reservations)
            return f"Tienes varias reservas. Indícame el código de la que quieres gestionar:\n{options}", intent
        reservation = reservation or reservations[0]
        self._remember_selected(state, reservation)

        if intent == "consult":
            state["mode"] = "idle"
            state.pop("pending_operation", None)
            return self._reservation_detail(reservation), intent

        if intent not in {"modify", "cancel"}:
            return (
                "Puedo informarte sobre el local y ayudarte a crear, consultar, modificar o cancelar una reserva. "
                "¿Qué necesitas?"
            ), "unknown"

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
                return {"response": chat.last_response, "duplicate": False, "intent": intent}

        # Contención continua: no se llegó a _process, por tanto no hubo
        # ninguna mutación de reserva.
        return {"response": "Estoy procesando otro mensaje tuyo. Vuelve a intentarlo en unos segundos.", "duplicate": False}
