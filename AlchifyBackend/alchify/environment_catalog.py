"""Explicit production configuration shared with the administrator catalog."""

import json
from pathlib import Path


CATALOG = json.loads(Path(__file__).with_name("environment-catalog.json").read_text(encoding="utf-8"))


def complete_environment(values: dict[str, str]) -> dict[str, str]:
    """Add missing settings without replacing declared values, including blanks."""
    result = dict(values)
    for item in CATALOG:
        name = item["name"]
        if name in result:
            continue
        default = item.get("defaultByRestaurant", {}).get(values.get("RESTAURANT_ID"), item["defaultValue"])
        fallback = values.get(item.get("fallbackVariable", ""), "").strip()
        result[name] = fallback or default
    return result
