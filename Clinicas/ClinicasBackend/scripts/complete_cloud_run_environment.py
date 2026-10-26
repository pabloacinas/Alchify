"""Validate clinics ownership and prepare private deployment env, never print values."""
import json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alchify_clinics.environment_catalog import complete_environment


def extract(service):
    container = service["spec"]["template"]["spec"]["containers"][0]
    entries = container.get("env", [])
    if any("valueFrom" in e for e in entries):
        raise ValueError(
            "Secret references need an explicit reference-preserving deployment path"
        )
    values = {e["name"]: e.get("value", "") for e in entries}
    if (
        values.get("APP_ENV") != "production"
        or not values.get("CLINIC_ID")
        or any(k.startswith("RESTAURANT_") for k in values)
    ):
        raise ValueError("Expected a production clinic service")
    if values.get("DB_NAME") != "alchify_clinics" or values.get("DATABASE_URL"):
        raise ValueError(
            "Cloud release must target the independent alchify_clinics database by socket"
        )
    if values.get("DB_USER") != "alchify_clinics_runtime" or not values.get(
        "CLINIC_ASSETS_BUCKET", ""
    ).startswith("alchify-clinics-"):
        raise ValueError("Expected dedicated clinics SQL user and bucket namespace")
    return complete_environment(values)


if __name__ == "__main__":
    values = extract(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    out = Path(sys.argv[2])
    out.write_text(json.dumps(values), encoding="utf-8")
    os.chmod(out, 0o600)
