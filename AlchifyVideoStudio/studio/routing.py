import json
from datetime import date
from pydantic import Field
from .domain import Record


class ModelCapability(Record):
    id: str
    provider: str
    verified: bool = False
    operations: list[str]
    durations: list[int]
    resolutions: list[str]
    ratios: list[str]
    max_references: int = 1
    first_last_frame: bool = False
    native_audio: bool = False
    identity_strength: float = Field(default=.8, ge=0, le=1)
    quality: float = Field(default=.8, ge=0, le=1)
    success_rate: float = Field(default=.5, ge=0, le=1)
    latency_seconds: int = 120
    healthy: bool = True
    microusd_per_second: int = Field(ge=0)


class Registry:
    def __init__(self, path):
        self.data = json.loads(path.read_text(encoding="utf-8"))
        self.models = [ModelCapability.model_validate(m) for m in self.data["models"]]

    def route(self, requirements, provider, excluded=(), override=None):
        choices = []
        for m in self.models:
            if m.provider != provider or not m.verified or not m.healthy or m.id in excluded:
                continue
            if override and m.id != override:
                continue
            if requirements.operation not in m.operations or requirements.resolution not in m.resolutions or requirements.aspect_ratio not in m.ratios:
                continue
            if requirements.reference_count > m.max_references or (requirements.first_last_frame and not m.first_last_frame) or (requirements.native_audio and not m.native_audio):
                continue
            if requirements.identity_critical and (m.identity_strength < .8 or requirements.operation != "image_to_video"):
                continue
            duration = next((d for d in sorted(m.durations) if d >= requirements.duration_seconds), None)
            if duration is None:
                continue
            cost = duration * m.microusd_per_second
            quality_weight = .5 if requirements.quality_tier == "final" else .3
            score = quality_weight*m.quality + .2*m.identity_strength + .2*m.success_rate - .2*(cost/5_000_000) - .1*(m.latency_seconds/600)
            choices.append((score, m.id, m, duration, cost))
        if not choices:
            raise ValueError("Ningún modelo verificado satisface las capacidades del plano")
        _, _, model, duration, cost = sorted(choices, key=lambda c: (-c[0], c[1]))[0]
        if provider != "fixture" and date.fromisoformat(self.data["prices_valid_until"]) < date.today():
            raise ValueError("Tarifas caducadas; actualiza el registry antes de generar")
        return model, duration, cost

    def stage_quote(self, stage, mode):
        if mode == "fixture":
            return 0
        if not self.data.get("paid_configuration_verified"):
            raise ValueError("Configura y verifica cuotas, acceso y tarifas antes de habilitar pagos")
        if date.fromisoformat(self.data["prices_valid_until"]) < date.today():
            raise ValueError("Tarifas caducadas")
        value = self.data["stage_max_microusd"].get(stage)
        if not isinstance(value, int) or value <= 0:
            raise ValueError(f"Falta máximo conservador de coste para {stage}")
        return value


def compile_prompt(scene):
    identity = f"Preserve the exact identity of {scene.actor_id}." if scene.actor_id else "Preserve the approved scene composition."
    return (f"{identity} No speech or lip movement. One continuous shot. "
            f"Subject action: {scene.action}. Scene: {scene.location}. "
            f"Lighting: {scene.lighting}. Shot: {scene.shot_type}. "
            f"Camera motion: {scene.camera_motion}. Style: {scene.style}. "
            "No generated text, subtitles, logos, scene cuts or extra limbs. Keep important content within the central safe area.")
