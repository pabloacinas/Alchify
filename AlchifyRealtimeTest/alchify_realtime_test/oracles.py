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

    if changed and not successful_confirmations:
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
    if claims_confirmation and not successful_confirmations:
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
    return issues


def _is_success(response: Any) -> bool:
    if not isinstance(response, dict):
        return False
    nested = response.get("result") if isinstance(response.get("result"), dict) else response
    return nested.get("exito") is True or nested.get("ok") is True
