"""Contratos, límites y utilidades sin efectos del chatbot de WhatsApp."""
from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import TypedDict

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

class ChatbotResult(TypedDict, total=False):
    response: str
    duplicate: bool
    intent: str

def normalizar_interpretacion(value: object) -> dict:
    base = _interpretation_empty()
    if not isinstance(value, dict):
        return base
    for key in base:
        if key in value:
            base[key] = value[key]
    if base["intent"] not in {"faq", "consult", "create", "modify", "cancel", "confirm", "reject", "reset", "unknown"}:
        base["intent"] = "unknown"
    if "intent_explicit" not in value:
        base["intent_explicit"] = base["intent"] in {"create", "consult", "modify", "cancel"}
    if "slot_evidence" not in value or not isinstance(base["slot_evidence"], dict):
        base["slot_evidence"] = None
    if not isinstance(base["ambiguous_fields"], list):
        base["ambiguous_fields"] = []
    return base
