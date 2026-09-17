"""Guardrails para hechos del restaurante que no pueden inferirse."""

from __future__ import annotations

import re
import unicodedata


def _normalize(text: str) -> str:
    value = unicodedata.normalize("NFKD", str(text or "").casefold())
    return "".join(character for character in value if not unicodedata.combining(character))


def accessibility_correction(text: str, restaurant_instructions: str) -> str | None:
    """Bloquea afirmaciones de accesibilidad sin evidencia documental."""
    query = _normalize(text)
    if not re.search(
        r"\b(accesibilidad|accesible|minusvali|discapacidad|movilidad\s+reducida|"
        r"silla\s+de\s+ruedas|bano[s]?\s+adaptad)\w*",
        query,
    ):
        return None
    instructions = _normalize(restaurant_instructions)
    explicit_facts = (
        r"dispone\s+de\s+acceso", r"cuenta\s+con\s+acceso",
        r"es\s+accesible", r"bano[s]?\s+(?:tambien\s+)?(?:esta[n]?\s+)?adaptad",
    )
    if any(re.search(pattern, instructions) for pattern in explicit_facts):
        return None
    if "equipo del restaurante debe confirmarlo" not in instructions:
        return None
    return (
        "La información disponible no confirma las condiciones de accesibilidad ni los baños "
        "adaptados. Responde brevemente que el equipo del restaurante debe confirmarlo. "
        "No afirmes que el local dispone de esos servicios."
    )
