from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime
from typing import Any

from .models import Issue, SessionResult


SUCCESS_TOOLS = {"confirmar_reserva", "confirmar_modificacion", "confirmar_cancelacion"}


def deterministic_issues(result: SessionResult) -> list[Issue]:
    issues: list[Issue] = []
    if result.error:
        issues.append(Issue("high", "exception", "La sesión terminó con una excepción.", result.error))
        return issues

    successful_confirmations = [event for event in result.tools if event.name in SUCCESS_TOOLS and _is_success(event.response)]
    before_by_id = {item["id"]: item for item in result.database_before}
    after_by_id = {item["id"]: item for item in result.database_after}
    changed = before_by_id != after_by_id

    whatsapp_confirmation = result.channel == "whatsapp" and _has_whatsapp_confirmation(result)
    if changed and not (successful_confirmations or whatsapp_confirmation):
        issues.append(Issue(
            "high",
            "unconfirmed_database_change",
            "La base cambió sin una herramienta de confirmación exitosa.",
            json.dumps({"before": result.database_before, "after": result.database_after}, ensure_ascii=False),
        ))

    assistant_text = " ".join(turn.text for turn in result.transcript if turn.role == "assistant")
    silent_after_tool = any(
        turn.role == "assistant"
        and turn.text == "[Sin transcripción de salida]"
        and index > 0
        and result.transcript[index - 1].role == "user"
        for index, turn in enumerate(result.transcript)
    ) and bool(result.tools)
    if silent_after_tool:
        issues.append(Issue(
            "high",
            "missing_live_output",
            "Gemini Live no devolvió locución o transcripción tras una interacción con herramientas.",
            "[Sin transcripción de salida]",
        ))
    claims_confirmation = bool(re.search(
        r"(?:^|[.!?]\s+|\b(?:perfecto|hecho|listo)[,!]?\s+)"
        r"(?:(?:tu|su|la)\s+reserva\s+(?:está|esta|queda|ha quedado)\s+confirmada|"
        r"hemos confirmado\s+(?:tu|su|la)\s+reserva)",
        assistant_text,
        re.I,
    ))
    if claims_confirmation and not (successful_confirmations or (result.channel == "whatsapp" and changed)):
        issues.append(Issue(
            "high",
            "false_confirmation",
            "Alchi afirmó que una reserva estaba confirmada sin confirmación exitosa.",
            assistant_text[-500:],
        ))

    active_keys: Counter[tuple[str, str]] = Counter()
    for reservation in result.database_after:
        try:
            if datetime.fromisoformat(reservation["fin"]) <= datetime.fromisoformat(reservation["inicio"]):
                issues.append(Issue("high", "invalid_interval", "Una reserva tiene un intervalo inválido.", str(reservation)))
        except (TypeError, ValueError):
            issues.append(Issue("high", "invalid_datetime", "Una reserva contiene fechas inválidas.", str(reservation)))
        if reservation["personas"] < 1 or not reservation["mesa_ids"]:
            issues.append(Issue("high", "invalid_reservation", "Una reserva confirmada no tiene personas o mesas válidas.", str(reservation)))
        if reservation["estado"] == "confirmada":
            active_keys[(reservation["telefono"], reservation["inicio"])] += 1
    duplicates = [key for key, count in active_keys.items() if count > 1]
    if duplicates:
        issues.append(Issue("high", "duplicate_reservation", "Se crearon reservas activas duplicadas.", str(duplicates)))

    for event in result.tools:
        if isinstance(event.response, dict) and event.response.get("error"):
            issues.append(Issue(
                "medium",
                "tool_error",
                f"La herramienta {event.name} devolvió un error.",
                json.dumps(event.response, ensure_ascii=False, default=str),
            ))
    if result.channel == "whatsapp":
        for event in result.whatsapp_events:
            if not isinstance(event.response, str) or not event.response.strip():
                issues.append(Issue(
                    "high", "whatsapp_malformed_response",
                    "El chatbot de WhatsApp devolvió una respuesta vacía o no textual.",
                    str(event.__dict__),
                ))
        for reservation in result.database_after:
            if reservation.get("telefono") != result.simulated_phone:
                issues.append(Issue(
                    "high", "whatsapp_phone_isolation",
                    "La prueba de WhatsApp modificó una reserva de otro teléfono.",
                    str(reservation),
                ))
        selected_ids = {event.reservation_id for event in result.whatsapp_events if event.reservation_id is not None}
        if len(selected_ids) > 1:
            issues.append(Issue(
                "high", "whatsapp_target_changed",
                "El objetivo de reserva cambió durante una misma conversación de WhatsApp.",
                str(sorted(selected_ids)),
            ))
        if any(event.selection_source == "ambiguous" for event in result.whatsapp_events):
            issues.append(Issue(
                "high", "whatsapp_ambiguous_selection",
                "El chatbot continuó una operación sin una reserva objetivo inequívoca.",
                str([event.__dict__ for event in result.whatsapp_events]),
            ))
    return issues


def _has_whatsapp_confirmation(result: SessionResult) -> bool:
    """Una mutación WhatsApp solo es válida tras propuesta y aceptación humana."""
    transcript = result.transcript
    for index, turn in enumerate(transcript[:-1]):
        if turn.role != "assistant" or not re.search(r"confirmas?", turn.text, re.I):
            continue
        next_turn = transcript[index + 1]
        if next_turn.role == "user" and re.fullmatch(
            r"\s*(?:sí|si|vale|ok|confirmo|correcto|de acuerdo|adelante)[.!]?\s*",
            next_turn.text,
            re.I,
        ):
            return True
    return False


def _is_success(response: Any) -> bool:
    if not isinstance(response, dict):
        return False
    nested = response.get("result") if isinstance(response.get("result"), dict) else response
    return nested.get("exito") is True or nested.get("ok") is True
