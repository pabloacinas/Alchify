"""Ejecuta el contrato real de sincronización del workflow con datos sintéticos."""

import json
import re
import sys
from pathlib import Path

import pytest


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/deploy-backend.yml"


def workflow_script(marker):
    source = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(re.escape(marker) + r"\n(.*?)\n          PY", source, re.S)
    assert match is not None
    return "\n".join(line[10:] for line in match.group(1).splitlines())


def service_config(variables):
    return {"spec": {"template": {"spec": {"containers": [{"env": variables}]}}}}


def test_workflow_preserves_empty_values_instead_of_treating_them_as_secrets(tmp_path, monkeypatch):
    variables = [{"name": name, "value": "synthetic"} for name in (
        "RESTAURANT_ID", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "DATABASE_URL",
    )] + [{"name": "TRANSFER_CALLER_ID"}, {"name": "TWILIO_TRANSFER_PHONE_NUMBER", "value": ""}]
    service = tmp_path / "service.json"
    output = tmp_path / "env.json"
    service.write_text(json.dumps(service_config(variables)), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["sync", str(service), str(output)])
    exec(compile(workflow_script('python - "${SERVICE_CONFIG}" "${JOB_ENV}" <<\'PY\''), "workflow-env-export", "exec"), {})
    exported = json.loads(output.read_text(encoding="utf-8"))
    assert exported["TRANSFER_CALLER_ID"] == ""
    assert exported["TWILIO_TRANSFER_PHONE_NUMBER"] == ""

    # Google devuelve name-only tanto para servicios como para jobs; el
    # verificador debe considerar equivalentes los dos formatos vacíos.
    job = tmp_path / "job.json"
    job.write_text(json.dumps({"spec": {"template": service_config([
        {"name": name, **({"value": value} if value else {})} for name, value in exported.items()
    ])}}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["verify", str(service), str(job)])
    exec(compile(workflow_script('python - "${SERVICE_CONFIG}" "${JOB_CONFIG}" <<\'PY\''), "workflow-env-verify", "exec"), {})


def test_workflow_still_rejects_real_secret_references(tmp_path, monkeypatch):
    service = tmp_path / "service.json"
    output = tmp_path / "env.json"
    service.write_text(json.dumps(service_config([{"name": "TWILIO_AUTH_TOKEN", "valueFrom": {
        "secretKeyRef": {"name": "synthetic-secret", "key": "latest"},
    }}])), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["sync", str(service), str(output)])
    with pytest.raises(SystemExit, match="referencias a secretos"):
        exec(compile(workflow_script('python - "${SERVICE_CONFIG}" "${JOB_ENV}" <<\'PY\''), "workflow-env-export", "exec"), {})
    assert not output.exists()
