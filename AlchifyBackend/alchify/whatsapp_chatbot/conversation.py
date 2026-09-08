"""Máquina de estados que dirige cada turno conversacional."""
from __future__ import annotations
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from alchify.config import Config
from .contracts import _affirmative, _codigo_cancelacion_rapida, _codigo_en, _greeting, _negative, normalizar_hora, normalizar_interpretacion

class ConversationMixin:
    @staticmethod
    def _requested_change_field(body: str) -> str | None:
        text = str(body or "").casefold()
        fields = (
            ("fecha", r"\b(?:la\s+)?fecha\b"),
            ("hora", r"\b(?:la\s+)?hora\b"),
            ("personas", r"\b(?:las?\s+)?(?:personas?|comensales?)\b"),
            ("ubicacion", r"\b(?:la\s+)?ubicaci[oó]n\b"),
        )
        normalized = re.sub(r"[^a-záéíóúüñ ]", " ", text)
        return next((name for name, pattern in fields if re.fullmatch(r"\s*" + pattern + r"\s*", normalized)), None)

    @staticmethod
    def _change_question(field: str) -> str:
        return {
            "fecha": "¿Para qué nueva fecha quieres cambiar la reserva?",
            "hora": "¿A qué nueva hora quieres cambiar la reserva?",
            "personas": "¿Para cuántas personas quieres cambiar la reserva?",
            "ubicacion": "¿A qué ubicación quieres cambiar la reserva?",
        }[field]

    @staticmethod
    def _asks_about_pending_reservation(body: str) -> bool:
        text = str(body or "").casefold()
        return bool(re.search(r"\b(?:de\s+qu[eé]\s+reserva|cu[aá]l\s+reserva|qu[eé]\s+reserva)\b", text))

    @staticmethod
    def _asks_active_count(body: str) -> bool:
        text = str(body or "").casefold()
        return bool(re.search(r"\b(?:cu[aá]ntas?|n[uú]mero\s+de|listar?)\b.*\breservas?\b|\breservas?\b.*\b(?:activas?|tengo)\b", text))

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
            reservations = self._owned_reservations(phone)
            if self._asks_about_pending_reservation(body) and mode != "confirm_create":
                reservation = self._select_owned(reservations, None, state.get("reservation_id"))
                if reservation:
                    return self._reservation_detail(reservation) + " " + self._pending_proposal_summary(state), "proposal_info"
            if self._asks_active_count(body):
                return self._active_reservations_summary(reservations), "consult"

        if interpretation is None:
            interpretation = self._interpreter(body, state, history)
        interpretation = normalizar_interpretacion(interpretation)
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
        # La identidad de la reserva sólo se toma de texto literal. Gemini
        # puede sugerir cambios, pero no redirigir una operación a otra reserva.
        reference = self._validated_reference(body, interpretation.get("reservation_reference"))
        model_code = str(interpretation.get("reservation_code") or "").strip()
        # Se acepta el formato legado alfanumérico sólo si está literalmente
        # escrito en el turno; nunca una alucinación del intérprete.
        code = _codigo_en(body) or (model_code.upper() if model_code and model_code.casefold() in body.casefold() else None)
        # AM/PM sólo es evidencia del mensaje actual. No confiamos en una
        # inferencia del modelo ni dejamos que se herede entre turnos.
        interpretation["time_meridiem"] = self._meridiem_from_body(body)

        # Los formatos inequívocos no dependen del modelo. Esto evita que una
        # extracción defectuosa deje una hora inválida persistida durante todo
        # un flujo de creación o modificación.
        if mode in {"collect_create", "collect_modify"}:
            explicit_times = re.findall(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)", body)
            if len(explicit_times) == 1:
                interpretation["time"] = normalizar_hora(":".join(explicit_times[0]))
            people_match = re.search(r"(?<!\d)(\d{1,3})\s*(?:personas?|comensales?)\b", body, re.IGNORECASE)
            if people_match:
                interpretation["people"] = int(people_match.group(1))
            local_date = datetime.now(ZoneInfo(Config.RESTAURANT_TIMEZONE)).date()
            if re.search(r"\bmañana\b", body, re.IGNORECASE):
                interpretation["date"] = (local_date + timedelta(days=1)).isoformat()
            elif re.search(r"\bhoy\b", body, re.IGNORECASE):
                interpretation["date"] = local_date.isoformat()

        if mode == "collect_modify":
            requested_field = self._requested_change_field(body)
            supplied = {
                "fecha": interpretation.get("date"), "hora": interpretation.get("time"),
                "personas": interpretation.get("people"), "ubicacion": interpretation.get("location"),
            }
            if requested_field and supplied.get(requested_field) is None:
                state["awaiting_change_field"] = requested_field
                return self._change_question(requested_field), "modify"
            awaiting = state.get("awaiting_change_field")
            if awaiting and supplied.get(awaiting) is not None:
                state.pop("awaiting_change_field", None)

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

        if mode == "collect_modify" and not code:
            # Fecha y hora en este modo son nuevos valores, no criterios para
            # cambiar silenciosamente a otra reserva del mismo teléfono.
            reservation = self._select_owned(reservations, None, state.get("reservation_id"))
        else:
            reservation = self._resolve_reservation(reservations, code, state, body, reference)
        if code and reservation is None:
            return "Ese código no corresponde a una reserva activa de este número.", intent
        if reservation is None and len(reservations) > 1:
            state["mode"] = "select_reservation"
            state["pending_operation"] = intent
            options = "\n".join(f"- {self._reservation_summary(item)}" for item in reservations)
            return f"Tienes varias reservas. Indícame el código de la que quieres gestionar:\n{options}", intent
        reservation = reservation or reservations[0]
        self._remember_selected(
            state, reservation,
            source=self._selection_source(reservations, code, body, state),
        )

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
