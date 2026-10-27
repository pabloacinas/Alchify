"""Ejecuta el contrato real de sincronización del workflow con datos sintéticos."""

import json
import re
import sys
import os
import shutil
import subprocess
from pathlib import Path

import pytest


WORKFLOW = Path(__file__).resolve().parents[3] / ".github/workflows/deploy-backend.yml"


@pytest.mark.parametrize("target,chalana,artesa,expected", [
    ("all", "pending", "pending", "alchify-alchi-burger alchify-caprichos-oviedo alchify-caprichos-salinas"),
    ("all", "", "pending", "alchify-alchi-burger alchify-caprichos-oviedo alchify-caprichos-salinas alchify-la-chalana"),
    ("all", "pending", "", "alchify-alchi-burger alchify-caprichos-oviedo alchify-caprichos-salinas alchify-artesa-ferrol"),
    ("all", "", "", "alchify-alchi-burger alchify-caprichos-oviedo alchify-caprichos-salinas alchify-la-chalana alchify-artesa-ferrol"),
    ("la-chalana", "pending", "pending", "alchify-la-chalana"),
    ("artesa-ferrol", "", "pending", "alchify-artesa-ferrol"),
])
def test_workflow_selects_empty_onboarding_and_activated_services(tmp_path, target, chalana, artesa, expected):
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    bash = str(git_bash) if os.name == "nt" and git_bash.exists() else shutil.which("bash")
    if not bash:
        pytest.skip("Bash is required to execute the actual workflow selection script")
    source = WORKFLOW.read_text(encoding="utf-8")
    block = re.search(r"- name: Select Cloud Run services.*?        run: \|\n(.*?)\n      - name:", source, re.S).group(1)
    script = "\n".join(line[10:] for line in block.splitlines())
    script = 'gcloud() { if [[ "$4" == "alchify-artesa-ferrol" ]]; then printf "%s\\n" "$ARTESA_FIXTURE"; else printf "%s\\n" "$CHALANA_FIXTURE"; fi; }\n' + script
    env_file = tmp_path / "github-env"
    def fixture(state):
        return json.dumps({"spec": {"template": {"metadata": {"annotations": {"alchify.co/onboarding": state}}}}})
    env = {**os.environ, "REQUESTED_TARGET": target, "PROJECT_ID": "synthetic", "REGION": "test",
           "GITHUB_ENV": env_file.as_posix(), "CHALANA_FIXTURE": fixture(chalana), "ARTESA_FIXTURE": fixture(artesa)}
    subprocess.run([bash, "-c", script], env=env, check=True, capture_output=True, text=True)
    assert env_file.read_text().strip() == f"SERVICES={expected}"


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
