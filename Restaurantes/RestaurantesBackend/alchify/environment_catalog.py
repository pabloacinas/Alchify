"""Explicit production configuration shared with the administrator catalog."""

import json
from pathlib import Path


CATALOG = json.loads(Path(__file__).with_name("environment-catalog.json").read_text(encoding="utf-8"))
RETIRED = {"MESSAGE_MODEL", "MAX_MENSAJES_HISTORIAL", "MAX_PARTY_SIZE", "RESERVATION_DURATION_MINUTES", "RESERVATION_DURATION_HOURS", "RESERVAS_REQUIEREN_CONFIRMACION", "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE"}


def complete_environment(values: dict[str, str]) -> dict[str, str]:
    """Add missing settings without replacing declared values, including blanks."""
    # Preserve a legacy channel during the one-time transition, including SMS.
    result = {name: value for name, value in values.items() if name not in RETIRED}
    if "RESERVATIONS_REQUIRE_CONFIRMATION" not in result and "RESERVAS_REQUIEREN_CONFIRMACION" in values:
        result["RESERVATIONS_REQUIRE_CONFIRMATION"] = values["RESERVAS_REQUIEREN_CONFIRMACION"]
    if not result.get("MESSAGE_CHANNEL", "").strip() and values.get("MESSAGE_MODEL", "").strip():
        result["MESSAGE_CHANNEL"] = values["MESSAGE_MODEL"]
    mode = result.get("ALCHIFY_MODE", "complete").strip().lower()
    if mode not in {"complete", "integrated"}:
        raise ValueError("ALCHIFY_MODE debe ser 'complete' o 'integrated'.")
    for item in CATALOG:
        name = item["name"]
        if item["scope"] == "development":
            if name == "TELEFONIA_PORT" or not result.get(name, "").strip():
                result.pop(name, None)
            continue
        if item["scope"] == "optional":
            if not result.get(name, "").strip():
                result.pop(name, None)
            continue
        if name in result:
            continue
        default = item.get("defaultByRestaurant", {}).get(values.get("RESTAURANT_ID"), item["defaultValue"])
        fallback = values.get(item.get("fallbackVariable", ""), "").strip()
        result[name] = fallback or default
    return result
