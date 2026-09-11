"""Normalización segura de identificadores humanos usados en búsquedas."""

from __future__ import annotations

import re
import unicodedata


def normalizar_nombre_busqueda(value: object) -> str:
    """Compara nombres sin depender de tildes, caja o separadores.

    No aplica coincidencia difusa: dos nombres distintos no deben acabar
    seleccionando automáticamente la reserva equivocada.
    """
    decomposed = unicodedata.normalize("NFKD", str(value or ""))
    without_marks = "".join(
        character for character in decomposed
        if not unicodedata.combining(character)
    )
    words = re.findall(r"[^\W_]+", without_marks.casefold(), flags=re.UNICODE)
    return " ".join(words)


def nombre_coincide(candidate: object, query: object) -> bool:
    normalized_query = normalizar_nombre_busqueda(query)
    if not normalized_query:
        return False
    return normalized_query in normalizar_nombre_busqueda(candidate)
