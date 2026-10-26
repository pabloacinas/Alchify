"""Prepare the isolated Alchify clinic voice environment; never invoke paid providers."""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
OVERRIDE = ROOT / "compose.voice.private.yaml"
STATE = ROOT / "local-call.private.json"
NGROK_PORT = 4042
PROFILE = "clinica-alchify"


def run(command, *, capture=False):
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=capture)
    if result.returncode:
        # Docker commands contain no secret arguments. Do not dump environment/config.
        raise RuntimeError(f"Command failed: {' '.join(command)}")
    return result.stdout.strip() if capture else None


def compose(*args):
    return run(["docker", "compose", "-f", "compose.yaml", "-f", OVERRIDE.name, *args])


def read_json(url):
    with urlopen(
        Request(url, headers={"ngrok-skip-browser-warning": "1"}), timeout=8
    ) as response:
        return json.load(response)


def wait_ready(url, *, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            result = read_json(url)
            if result.get("status") == "ready":
                return
        except (OSError, HTTPException, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError(f"Readiness check failed: {url}")


def prepare_environment():
    if not ENV.exists():
        shutil.copyfile(ROOT / ".env.example", ENV)
        for key, value in {
            "APP_JWT_SECRET": secrets.token_urlsafe(48),
            "INTERNAL_DISPATCH_SECRET": secrets.token_urlsafe(48),
            "INITIAL_APP_PASSWORD": secrets.token_urlsafe(24),
            "MESSAGE_CHANNEL": "none",
            "WHATSAPP_CHATBOT_ENABLED": "false",
            "CALL_TRANSFER_ENABLED": "false",
        }.items():
            set_key(ENV, key, value, quote_mode="always")
    values = dotenv_values(ENV)
    if values.get("APP_ENV") != "development" or values.get("CLINIC_ID") not in {
        "clinica-demo",
        PROFILE,
    }:
        raise RuntimeError("This launcher only accepts the local demo environment")
    # Never silently inherit production identities or a caller's shell overrides.
    for key in values:
        if key in os.environ:
            raise RuntimeError(
                f"Unset shell variable {key} before using the local launcher"
            )
    settings = {
        "CLINIC_ID": PROFILE,
        "INITIAL_APP_USERNAME": PROFILE,
        "DATABASE_URL": "postgresql+psycopg://clinics:clinics_local@127.0.0.1:55434/alchify_clinics",
        "CLINIC_ASSETS_DIR": "./examples/clinica-alchify/assets",
        "CLINIC_ASSETS_BUCKET": "",
        "CLINIC_CONTACT_EMAIL": "recepcion@clinica-alchify.example",
        "AUTH_COOKIE_SECURE": "true",
        "TWILIO_VALIDATE_SIGNATURES": "true",
    }
    for key, value in settings.items():
        set_key(ENV, key, value, quote_mode="always")
    values = dotenv_values(ENV)
    environment = {"CLINIC_ASSETS_DIR": "/app/clinic-assets"}
    volumes = [
        {
            "type": "bind",
            "source": str(ROOT / "examples/clinica-alchify/assets"),
            "target": "/app/clinic-assets",
            "read_only": True,
        }
    ]
    if values.get("GEMINI_LIVE_PROVIDER", "vertex") == "vertex":
        adc = Path(
            os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            or Path(os.environ.get("APPDATA", Path.home() / ".config"))
            / "gcloud/application_default_credentials.json"
        )
        if not adc.is_file():
            raise RuntimeError(
                "Google ADC missing: run gcloud auth application-default login"
            )
        environment["GOOGLE_APPLICATION_CREDENTIALS"] = "/var/run/google/adc.json"
        volumes.append(
            {
                "type": "bind",
                "source": str(adc.resolve()),
                "target": "/var/run/google/adc.json",
                "read_only": True,
            }
        )
    elif not values.get("GEMINI_API_KEY"):
        raise RuntimeError("Gemini API key is missing from the private .env")
    # JSON is a valid YAML document and safely quotes Windows paths.
    OVERRIDE.write_text(
        json.dumps(
            {
                "services": {
                    "backend": {
                        "environment": environment,
                        "volumes": volumes,
                    }
                }
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return values


def tunnel():
    api = f"http://127.0.0.1:{NGROK_PORT}/api/tunnels"
    try:
        tunnels = read_json(api)["tunnels"]
    except (URLError, TimeoutError):
        tunnels = None
    if tunnels is None:
        executable = shutil.which("ngrok")
        if not executable:
            raise RuntimeError("ngrok is not installed")
        log = ROOT / "ngrok.private.log"
        checked = run([executable, "config", "check"], capture=True)
        match = re.search(r"at\s+(.+?)[\r\n]*$", checked)
        config_path = Path(match.group(1).strip()) if match else None
        if not config_path or not config_path.is_file():
            # Windows Store apps virtualize the default path returned by the CLI.
            candidates = list(
                (Path(os.environ.get("LOCALAPPDATA", "")) / "Packages").glob(
                    "*ngrok*/LocalCache/Local/ngrok/ngrok.yml"
                )
            )
            if len(candidates) != 1:
                raise RuntimeError(
                    "Cannot resolve the ngrok config; existing settings were preserved"
                )
            config_path = candidates[0]
        extra_config = ROOT / "ngrok.voice.private.yml"
        extra_config.write_text(
            json.dumps(
                {
                    "version": "3",
                    "agent": {
                        "web_addr": f"127.0.0.1:{NGROK_PORT}",
                        "remote_management": False,
                    },
                }
            ),
            encoding="utf-8",
        )
        # Dedicated inspector port, no changes to the user's ngrok token/config.
        command = [
            executable,
            "http",
            "http://127.0.0.1:8082",
            "--inspect=false",
            f"--config={config_path},{extra_config}",
            "--log=stdout",
            "--log-format=json",
        ]
        kwargs = {}
        if os.name == "nt":
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            kwargs = {
                "startupinfo": startup,
                "creationflags": subprocess.CREATE_NO_WINDOW,
            }
        with log.open("ab") as output:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                **kwargs,
            )
        for _ in range(35):
            try:
                tunnels = read_json(api)["tunnels"]
                if tunnels:
                    break
            except (URLError, TimeoutError):
                pass
            if process.poll() is not None:
                raise RuntimeError(
                    "ngrok exited; inspect ngrok.private.log (do not publish its credentials)"
                )
            time.sleep(1)
    for item in tunnels or []:
        if item["public_url"].startswith("https://") and item["config"]["addr"] in {
            "http://127.0.0.1:8082",
            "http://localhost:8082",
            "localhost:8082",
        }:
            return item["public_url"].rstrip("/")
    raise RuntimeError("No clinics tunnel found; other tunnels were preserved")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Prepare API without starting a tunnel",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="Reuse already built runtime and migration images",
    )
    args = parser.parse_args()
    prepare_environment()
    if not args.no_build:
        compose("build", "backend", "bootstrap", "migrate")
    compose("up", "-d", "postgres")
    compose("run", "--rm", "--no-deps", "migrate")
    compose("run", "--rm", "--no-deps", "bootstrap")
    compose(
        "run",
        "--rm",
        "--no-deps",
        "backend",
        "python",
        "scripts/configure_clinic.py",
        "examples/clinica-alchify/clinic.json",
        "--assets-dir",
        "/app/clinic-assets",
    )
    # Validate ADC inside the actual runtime container, without a Gemini generation.
    if dotenv_values(ENV).get("GEMINI_LIVE_PROVIDER", "vertex") == "vertex":
        compose(
            "run",
            "--rm",
            "--no-deps",
            "backend",
            "python",
            "-c",
            "import google.auth; from google.auth.transport.requests import Request; "
            "c,p=google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform']); "
            "c.refresh(Request()); assert c.valid; print('Google ADC refresh: OK')",
        )
    # Start the signed-webhook configuration before making any public tunnel.
    compose("up", "-d", "--no-deps", "backend")
    wait_ready("http://127.0.0.1:8082/health/ready")
    public_url = None if args.local_only else tunnel()
    if public_url:
        set_key(
            ENV,
            "TELEFONIA_PUBLIC_HOST",
            urlsplit(public_url).netloc,
            quote_mode="always",
        )
    compose("up", "-d", "--no-deps", "backend")
    wait_ready("http://127.0.0.1:8082/health/ready")
    if public_url:
        wait_ready(public_url + "/health/ready")
    token_set = bool(dotenv_values(ENV).get("TWILIO_AUTH_TOKEN"))
    state = {
        "clinic_id": PROFILE,
        "api": "http://127.0.0.1:8082",
        "public_url": public_url,
        "voice_webhook": public_url + "/voice" if public_url else None,
        "method": "POST",
        "twilio_token_configured": token_set,
        "note": "Clínica Dental Alchify; local appointments database",
    }
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2))
    if not token_set:
        print(
            "Pending Twilio: fill TWILIO_AUTH_TOKEN in .env, configure the test number webhook,"
        )
        print(
            "then rerun this launcher with --no-build. Unsigned requests are rejected."
        )


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as error:
        print(f"Preparation failed: {error}", file=sys.stderr)
        sys.exit(1)
