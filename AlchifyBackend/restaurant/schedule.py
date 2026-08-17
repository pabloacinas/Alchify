"""Lectura del horario operativo definido por el PDF del restaurante."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from restaurant.config import SCHEDULE_PDF_PATH


_WEEKDAY_BY_NAME = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "domingo": 6,
}
_WEEKDAY_NAMES = tuple(_WEEKDAY_BY_NAME)
_RANGO_HORAS = re.compile(r"(\d{1,2}:\d{2})\s*[–-]\s*(\d{1,2}:\d{2})")


@dataclass(frozen=True)
class RestaurantSchedule:
    """Días de cierre y turnos de cocina extraídos del PDF."""

    closed_weekdays: frozenset[int]
    kitchen_periods: tuple[tuple[str, str], ...]


def _normalizar(texto: str) -> str:
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(caracter) != "Mn"
    )


def _weekday_numbers(texto: str) -> frozenset[int]:
    return frozenset(
        numero for nombre, numero in _WEEKDAY_BY_NAME.items() if re.search(rf"\b{nombre}\b", texto)
    )


def _extract_schedule(pdf_path: Path) -> RestaurantSchedule:
    texto = _normalizar("\n".join(page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages))

    cierre = re.search(r"([^\n]+):\s*cerrado", texto)
    closed_weekdays = _weekday_numbers(cierre.group(1)) if cierre else frozenset()

    cocina = texto.partition("servicio de cocina")[2]
    kitchen_periods = tuple(_RANGO_HORAS.findall(cocina))
    if not kitchen_periods:
        raise ValueError(f"No se han encontrado turnos de cocina en {pdf_path}")

    return RestaurantSchedule(closed_weekdays, kitchen_periods)


@lru_cache(maxsize=4)
def _load_schedule_cached(pdf_path: str, modified_at_ns: int) -> RestaurantSchedule:
    return _extract_schedule(Path(pdf_path))


def load_schedule() -> RestaurantSchedule:
    """Carga el horario actual del PDF y lo invalida cuando este se modifica."""
    pdf_path = Path(SCHEDULE_PDF_PATH)
    return _load_schedule_cached(str(pdf_path), pdf_path.stat().st_mtime_ns)


def closed_days_text() -> str:
    """Devuelve los días de cierre en formato natural para mensajes al cliente."""
    days = [_WEEKDAY_NAMES[number] for number in sorted(load_schedule().closed_weekdays)]
    if len(days) < 2:
        return "".join(days)
    return f"{', '.join(days[:-1])} y {days[-1]}"
