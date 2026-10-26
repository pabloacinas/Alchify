import json
from pathlib import Path

CATALOG = json.loads(
    Path(__file__).with_name("environment-catalog.json").read_text(encoding="utf-8")
)


def complete_environment(values):
    result = dict(values)
    for item in CATALOG:
        if item["scope"] == "production":
            result.setdefault(item["name"], item["defaultValue"])
    return result
