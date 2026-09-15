import json
from datetime import date
from pydantic import Field
from .domain import Record


class ModelCapability(Record):
    id: str
    provider: str
    verified: bool = False
    documented: bool = False
    contract_tested: bool = False
    live_verified: bool = False
    operations: list[str]
    durations: list[int]
    resolutions: list[str]
    ratios: list[str]
    tiers: list[str] = Field(default_factory=lambda: ["standard"])
    controls: dict[str, int | bool] = Field(default_factory=dict)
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
        self.tts_models = self.data.get("tts_models", [])

    @staticmethod
    def _supports_controls(model, requirements):
        controls = model.controls
        if requirements.first_frame and not controls.get("first_frame", False):
            return False
        if requirements.last_frame and not controls.get("last_frame", False):
            return False
        if requirements.subject_reference_images > controls.get("subject_reference_images", 0):
            return False
        return requirements.reference_images <= controls.get("reference_images", 0)

    def route(self, requirements, provider, excluded=(), override=None):
        choices = []
        for m in self.models:
            if m.provider != provider or not m.verified or not m.healthy or m.id in excluded:
                continue
            if override and m.id != override:
                continue
            if requirements.operation not in m.operations or requirements.resolution not in m.resolutions or requirements.aspect_ratio not in m.ratios:
                continue
            if requirements.quality_tier not in m.tiers or not self._supports_controls(m, requirements) or (requirements.native_audio and not m.native_audio):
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

    def route_tts(self, direction, provider, override=None):
        wanted_provider = direction.provider or provider
        wanted_model = override or direction.model
        for model in self.tts_models:
            if model["provider"] != wanted_provider:
                continue
            if wanted_model and model["id"] != wanted_model:
                continue
            if not model.get("contract_tested") or not model.get("healthy", True):
                continue
            controls = model.get("controls", {})
            if direction.audio_tags and not controls.get("audio_tags", False):
                continue
            if direction.locale not in model.get("locales", []):
                continue
            return model
        raise ValueError("Ningún modelo TTS probado por contrato satisface la dirección de voz")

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
