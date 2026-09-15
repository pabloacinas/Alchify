"""Generate or resume one minimal paid Veo clip for provider verification."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import google.auth
from google.auth.transport.requests import AuthorizedSession
from google.cloud import storage

from dotenv import load_dotenv
load_dotenv()

import os

MODELS = ["veo-3.1-fast-generate-001"]
PROJECT = os.getenv("STUDIO_GCP_PROJECT", "alchify")
LOCATION = os.getenv("STUDIO_VIDEO_LOCATION", "us-central1")
BUCKET = os.environ["STUDIO_GCS_BUCKET"]
PROMPT = (
    "Vertical 9:16 realistic AI UGC footage."

    "A friendly Spanish restaurant manager in her early thirties stands near the "
    "service counter during a busy dinner shift. Medium shot, subtle handheld phone "
    "camera, warm practical restaurant lighting, natural skin texture and realistic "
    "candid movement."

    "She looks briefly toward the ringing phone and says naturally in Spanish from "
    "Spain: \"Otra llamada que no podemos atender.\""

    "Dialogue: natural female Spanish voice from Spain, conversational, slightly "
    "concerned, not an announcer."

    "SFX: a restaurant phone ringing nearby."
    "Ambient sound: realistic busy restaurant ambience, low conversations, plates "
    "and cutlery in the background."

    "No subtitles, no text overlays, no logos, no cuts. Keep the subject inside the "
    "central safe area."
)


def url(model: str, method: str) -> str:
    return (
        f"https://{LOCATION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{LOCATION}/"
        f"publishers/google/models/{model}:{method}"
    )


def post(session: AuthorizedSession, endpoint: str, payload: dict) -> dict:
    response = session.post(endpoint, json=payload, timeout=180)
    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:1200]}")
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path(".studio/vertex-smoke"))
    parser.add_argument("--poll-seconds", type=int, default=15)
    parser.add_argument("--timeout-seconds", type=int, default=900)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    state_path = args.output_dir / "operation.json"
    result_path = args.output_dir / "result.json"

    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(credentials)

    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        print(f"Reanudando {state['model']}: {state['operation_name']}", flush=True)
    else:
        request = {
            "instances": [{"prompt": PROMPT}],
            "parameters": {
                "aspectRatio": "9:16",
                "durationSeconds": 4,
                "resolution": "720p",
                "sampleCount": 1,
                "generateAudio": True,
                "storageUri": f"gs://{BUCKET}/vertex-smoke/",
            },
        }
        errors: list[str] = []
        for model in MODELS:
            try:
                submitted = post(session, url(model, "predictLongRunning"), request)
                state = {
                    "model": model,
                    "operation_name": submitted["name"],
                    "submitted_at": time.time(),
                    "project": PROJECT,
                    "location": LOCATION,
                    "bucket": BUCKET,
                    "request": request,
                }
                state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"Enviada con {model}: {state['operation_name']}", flush=True)
                break
            except (RuntimeError, KeyError) as exc:
                errors.append(f"{model}: {exc}")
        else:
            raise RuntimeError("No se pudo enviar la prueba:\n" + "\n".join(errors))

    deadline = time.time() + args.timeout_seconds
    while time.time() < deadline:
        status = post(
            session,
            url(state["model"], "fetchPredictOperation"),
            {"operationName": state["operation_name"]},
        )
        (args.output_dir / "last-status.json").write_text(
            json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if status.get("done"):
            if status.get("error"):
                raise RuntimeError(json.dumps(status["error"], ensure_ascii=False))
            videos = status.get("response", {}).get("videos", [])
            if not videos:
                raise RuntimeError("La operación terminó sin vídeo; puede haber intervenido un filtro de contenido")
            uri = videos[0].get("gcsUri") or videos[0].get("gcs_uri")
            prefix = f"gs://{BUCKET}/"
            if not uri or not uri.startswith(prefix):
                raise RuntimeError(f"URI de salida inesperada: {uri!r}")
            output = args.output_dir / "ugc-smoke.mp4"
            storage.Client(project=PROJECT, credentials=credentials).bucket(BUCKET).blob(uri[len(prefix):]).download_to_filename(output)
            result = {
                "model": state["model"],
                "operation_name": state["operation_name"],
                "gcs_uri": uri,
                "local_output": str(output.resolve()),
                "duration_seconds_requested": 4,
                "resolution": "720p",
                "aspect_ratio": "9:16",
                "audio": state["request"]["parameters"].get("generateAudio", False),
                "completed_at": time.time(),
            }
            result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
            return
        print("Generación en curso…", flush=True)
        time.sleep(args.poll_seconds)
    raise TimeoutError(f"La operación sigue activa. Reanuda con el mismo comando; estado: {state_path}")


if __name__ == "__main__":
    main()
