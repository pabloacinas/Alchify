"""Selección determinista y segura de reservas del cliente."""
from __future__ import annotations
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from alchify.config import Config
from alchify.restaurant.runtime import get_restaurant_config
from .contracts import REFERENCE_TTL, _codigo_en, _iso

class SelectionMixin:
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
