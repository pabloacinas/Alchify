"""Audita Content Templates con GET; nunca envía mensajes ni modifica Twilio.

Ejecutar como módulo desde la raíz del backend:
python -m scripts.audit_whatsapp_templates --cloud-run-service alchify-artesa-ferrol --project alchify
"""

import argparse
import json
import shutil
import subprocess

from alchify.config import Config
from alchify.messaging.template_contracts import TEMPLATE_FIELDS, audit_template


def cloud_run_settings(service, project, region):
    """Leer únicamente las credenciales y SID necesarios, sin imprimir secretos."""
    gcloud = shutil.which("gcloud.cmd") or shutil.which("gcloud")
    if not gcloud:
        raise RuntimeError("gcloud_no_disponible")
    result = subprocess.run(
        [gcloud, "run", "services", "describe", service, "--project", project,
         "--region", region, "--format=json"], capture_output=True, text=True, check=True,
    )
    service_data = json.loads(result.stdout)
    env = {item["name"]: item for item in service_data["spec"]["template"]["spec"]["containers"][0].get("env", [])}
    settings = {}
    for name in (*TEMPLATE_FIELDS, "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
        item = env.get(name, {})
        if "value" in item:
            settings[name] = item["value"]
        elif ref := item.get("valueFrom", {}).get("secretKeyRef"):
            result = subprocess.run(
                [gcloud, "secrets", "versions", "access", ref["key"], "--secret", ref["name"],
                 "--project", project], capture_output=True, text=True, check=True,
            )
            settings[name] = result.stdout.strip()
    return settings


def audit_configured_templates(settings, fetch):
    rows = []
    for setting, fields in TEMPLATE_FIELDS.items():
        sid = settings.get(setting, "")
        row = {"setting": setting, "sid": sid, "fields": dict(enumerate(fields, start=1))}
        if not sid:
            rows.append({**row, "status": "missing"})
            continue
        try:
            content = fetch(sid)
            errors = audit_template(setting, content)
            rows.append({**row, "status": "invalid" if errors else "ok", "errors": errors,
                         "body": content.get("types", {}).get("twilio/text", {}).get("body")})
        except Exception as error:
            # No imprimir respuestas ni excepciones del proveedor: pueden incluir credenciales.
            rows.append({**row, "status": "error", "error": type(error).__name__})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud-run-service")
    parser.add_argument("--project")
    parser.add_argument("--region", default="europe-southwest1")
    parser.add_argument("--require-all", action="store_true", help="Falla también si falta alguno de los ocho SID.")
    args = parser.parse_args(argv)
    if args.cloud_run_service and not args.project:
        parser.error("--cloud-run-service requiere --project")
    try:
        settings = (
            cloud_run_settings(args.cloud_run_service, args.project, args.region)
            if args.cloud_run_service else
            {name: getattr(Config, name, "") for name in (*TEMPLATE_FIELDS, "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN")}
        )
        if not settings.get("TWILIO_ACCOUNT_SID") or not settings.get("TWILIO_AUTH_TOKEN"):
            raise RuntimeError("credenciales_twilio_ausentes")
        from twilio.rest import Client
        client = Client(settings["TWILIO_ACCOUNT_SID"], settings["TWILIO_AUTH_TOKEN"])

        def fetch(sid):
            content = client.content.v1.contents(sid).fetch()
            return {"variables": content.variables, "types": content.types}

        rows = audit_configured_templates(settings, fetch)
    except Exception as error:
        print(json.dumps({"status": "error", "error": type(error).__name__}))
        return 1
    print(json.dumps(rows, ensure_ascii=True, indent=2))
    return int(any(row["status"] in {"invalid", "error"} or
                   (args.require_all and row["status"] == "missing") for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
