"""Selección determinista y segura de reservas del cliente."""
from __future__ import annotations
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from alchify.config import Config
from alchify.restaurant.runtime import get_restaurant_config
from .contracts import REFERENCE_TTL, _codigo_en, _iso

class SelectionMixin:
    @staticmethod
    def _location_name(location_id: str) -> str:
        if not location_id and Config.ALCHIFY_MODE == "integrated":
            return "zona sin especificar"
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

    def _remember_selected(self, state: dict, reservation: dict, *, source: str = "single_active") -> None:
        state["selected_reservation"] = {
            "id": reservation["id"],
            "code": reservation["codigo_confirmacion"],
            "version": _iso(reservation.get("actualizado_en")),
            "expires_at": (datetime.now(timezone.utc) + REFERENCE_TTL).isoformat(),
        }
        # Claves de compatibilidad de propuestas ya persistidas.
        state["reservation_id"] = reservation["id"]
        state["reservation_version"] = _iso(reservation.get("actualizado_en"))
        state["selection_source"] = source

    @staticmethod
    def _clear_flow(state: dict, *, preserve_selection: bool = True) -> None:
        kept = {"_turn_index": state["_turn_index"]} if "_turn_index" in state else {}
        if preserve_selection:
            for key in ("selected_reservation", "reservation_id", "reservation_version", "selection_source"):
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
        """Resuelve la reserva sin permitir que Gemini cambie el objetivo.

        Los datos extraídos por el modelo son cambios solicitados, no una
        identidad de reserva. Sólo un código u ordinal literalmente escrito
        por el cliente puede reemplazar una selección ya fijada.
        """
        code = str(code or _codigo_en(body) or "").strip() or None
        if code:
            return self._select_owned(reservations, code)
        text = str(body or "").casefold()
        ordinals = {
            "primera": 0, "primero": 0, "segunda": 1, "segundo": 1,
            "tercera": 2, "tercero": 2, "cuarta": 3, "cuarto": 3,
        }
        ordinal = next((position for word, position in ordinals.items() if re.search(rf"\b{word}\b", text)), None)
        numeric = re.search(r"\b([1-9])(?:ª|º|a|o)\b", text)
        if numeric:
            ordinal = int(numeric.group(1)) - 1
        if ordinal is not None:
            return reservations[ordinal] if 0 <= ordinal < len(reservations) else None

        # Referencia natural únicamente con una cláusula inequívoca de
        # objetivo ("la reserva de hoy..."). Una hora tras "cámbiala para"
        # es siempre un cambio, nunca un selector.
        target_day = re.search(r"\bla\s+(?:reserva\s+)?de\s+(hoy|mañana)\b", text)
        if target_day:
            local_today = datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE)).date()
            wanted_date = local_today if target_day.group(1) == "hoy" else local_today + timedelta(days=1)
            candidates = [item for item in reservations if str(item.get("fecha")) == wanted_date.isoformat()]
            time_match = re.search(r"\ba\s+las\s+([01]?\d|2[0-3])(?::([0-5]\d))?\b", text)
            if time_match:
                hour, minute = int(time_match.group(1)), time_match.group(2) or "00"
                candidates = [item for item in candidates if str(item.get("hora")) == f"{hour:02d}:{minute}"]
            return candidates[0] if len(candidates) == 1 else None

        if re.search(r"\b(?:última|ultima|más reciente|mas reciente)\b", text):
            return reservations[0] if reservations else None
        selected = self._selected_owned(reservations, state)
        if selected:
            return selected
        return reservations[0] if len(reservations) == 1 else None

    def _pin_explicit_reservation_reference(self, phone: str, state: dict, body: str) -> dict | None:
        """Fija una referencia explícita a la reserva más reciente."""
        text = re.sub(r"[^a-záéíóúüñ0-9 ]", "", str(body or "").casefold()).strip()
        short_references = {
            "la última", "la ultima", "última", "ultima",
            "la más reciente", "la mas reciente", "más reciente", "mas reciente",
        }
        mentions_latest_reservation = re.search(
            r"\b(?:última|ultima)\s+reserva\b|\breserva\s+(?:más|mas)\s+reciente\b",
            text,
        )
        if text not in short_references and not mentions_latest_reservation:
            return None
        reservations = self._owned_reservations(phone)
        reservation = self._resolve_reservation(reservations, None, state, body)
        if reservation:
            self._remember_selected(
                state,
                reservation,
                source=self._selection_source(reservations, None, body, {}),
            )
        return reservation

    @staticmethod
    def _selection_source(reservations: list[dict], code: str | None, body: str, state: dict) -> str:
        if code:
            return "explicit_code"
        text = str(body or "").casefold()
        if re.search(r"\b(?:primera|primero|segunda|segundo|tercera|tercero|cuarta|cuarto)\b|\b[1-9](?:ª|º|a|o)\b", text):
            return "user_choice"
        if re.search(r"\b(?:última|ultima|más reciente|mas reciente)\b", text):
            return "most_recent"
        if state.get("selected_reservation"):
            return "last_notification" if state.get("notified_at") else "pinned_flow"
        return "single_active" if len(reservations) == 1 else "ambiguous"

    def _active_reservations_summary(self, reservations: list[dict]) -> str:
        if not reservations:
            return "No tienes reservas activas asociadas a este número."
        if len(reservations) == 1:
            return "Tienes una reserva activa: " + self._reservation_summary(reservations[0])
        options = "\n".join(f"- {self._reservation_summary(item)}" for item in reservations)
        return f"Tienes {len(reservations)} reservas activas:\n{options}"

    @staticmethod
    def _select_owned(reservations: list[dict], code: str | None, reservation_id=None) -> dict | None:
        for reservation in reservations:
            if reservation_id is not None and reservation["id"] == reservation_id:
                return reservation
            if code and reservation["codigo_confirmacion"].upper() == code.upper():
                return reservation
        return None
