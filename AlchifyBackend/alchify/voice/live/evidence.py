"""Interpretación conservadora de evidencia aportada por el cliente."""

from __future__ import annotations

import re
import unicodedata


def normalize_intent_text(text: str) -> str:
    value = unicodedata.normalize("NFKD", str(text or "").casefold())
    value = "".join(character for character in value if not unicodedata.combining(character))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def classify_confirmation(text: str) -> str:
    """Clasifica una confirmación sin convertir una duda en autorización."""
    normalized = normalize_intent_text(text)
    if not normalized:
        return "ambigua"
    if normalized in {"no hay problema", "ningun problema", "sin problema"}:
        return "afirmativa"

    correction_patterns = (
        r"\bno\b", r"\bincorrect[oa]s?\b", r"\bmal\b", r"\berror\b",
        r"\bequivocad[oa]s?\b", r"\bcambi(?:a|ar|aria|o)\b",
        r"\bmodific(?:a|ar|aria|o)\b", r"\bcorreg(?:ir|iria|imos|id[oa])\b",
        r"\bmejor\b", r"\bpero\b", r"\ben vez de\b",
    )
    if any(re.search(pattern, normalized) for pattern in correction_patterns):
        return "rechazada"

    clear_acceptances = {
        "si", "correcto", "correcta", "exacto", "exactamente", "confirmo",
        "de acuerdo", "vale", "adelante", "todo correcto", "todo bien",
        "los datos son correctos", "esta bien", "asi es", "perfecto",
        "claro", "por supuesto", "ok", "si claro", "si correcto",
        "si correcta", "si exacto", "si perfecto", "si confirmo", "si adelante",
        "si de acuerdo", "si por supuesto",
        "si es correcto", "si es correcta", "si esta correcto", "si esta correcta",
    }
    if normalized in clear_acceptances:
        return "afirmativa"
    # La transcripción Live puede repetir una confirmación breve en varios
    # fragmentos ("sí, sí") o concatenarlos ("sísí"). Sigue siendo el mismo
    # consentimiento explícito, no una respuesta nueva ni ambigua.
    if normalized.replace(" ", "") in {"sisi", "sisisi"}:
        return "afirmativa"
    if re.fullmatch(r"(?:si\s+)?(?:todo\s+)?(?:correcto|bien)(?:\s+amigo)?", normalized):
        return "afirmativa"
    return "ambigua"


def mentioned_hours(text: str) -> tuple[str, ...]:
    """Detecta ninguna, una o varias horas sin duplicar fragmentos HH:MM."""
    original = str(text or "")
    normalized = normalize_intent_text(original)
    with_punctuation = unicodedata.normalize("NFKD", original.casefold())
    with_punctuation = "".join(
        character for character in with_punctuation if not unicodedata.combining(character)
    )
    mentions = []
    for match in re.finditer(r"\b(?:[01]?\d|2[0-3])\s*(?::|y)\s*[0-5]\d\b", original):
        mentions.append(match.group(0))
    for match in re.finditer(
        r"(?:\ba\s+las?\s+|[,;]\s*|\bo\s+(?:a\s+las?\s+)?)"
        r"(\d{1,2})(?!\d|\s*(?::|y)\s*\d)",
        with_punctuation,
    ):
        mentions.append(match.group(1))
    word_hours = "una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce"
    for match in re.finditer(
        rf"\ba\s+las?\s+({word_hours})(?:\s+y\s+(?:cuarto|media|[a-z]+))?\b",
        normalized,
    ):
        mentions.append(match.group(0))
    if re.search(r"\bdentro\s+de\b|\bmediodia\b|\bmedianoche\b", normalized):
        mentions.append("relativa")
    return tuple(dict.fromkeys(mentions))
