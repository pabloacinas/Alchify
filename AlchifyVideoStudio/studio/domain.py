from __future__ import annotations

import hashlib
import json
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


def uid() -> str:
    return uuid4().hex


def digest(value: object) -> str:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class AssetReference(Record):
    asset_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    role: Literal["character", "location", "ui", "brand", "voice", "music", "sfx", "first_frame", "last_frame", "clip", "render"]


class Asset(Record):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    version: int = Field(ge=1)
    kind: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    object_key: str
    mime: str
    bytes: int = Field(gt=0)
    rights: str = Field(min_length=3)
    approved: bool = False
    provenance: dict = Field(default_factory=dict)

    def ref(self, role: str) -> AssetReference:
        return AssetReference(asset_id=self.id, version=self.version, sha256=self.sha256, role=role)


class BudgetPolicy(Record):
    project_microusd: int = Field(default=20_000_000, ge=0)
    scene_microusd: int = Field(default=5_000_000, ge=0)
    max_retries: int = Field(default=2, ge=0, le=4)


class VoiceDirection(Record):
    """Portable direction. A provider decides which controls it can honor."""
    provider: str | None = None
    model: str | None = None
    base_voice: str = "Kore"
    style_instructions: str = "Locución publicitaria natural, cercana y expresiva."
    tone_emotion: str = "cálido, seguro y optimista"
    pace: str = "ritmo conversacional ágil, con pausas breves para los beneficios"
    locale: str = "es-ES"
    accent: str = "español de España"
    audio_tags: list[str] = Field(default_factory=list, max_length=12)


class CreativeBrief(Record):
    title: str = Field(min_length=3, max_length=150)
    objective: str = Field(min_length=3, max_length=1000)
    audience: str = Field(default="Responsables de restaurantes", max_length=1000)
    product_claims: list[str] = Field(default_factory=list, max_length=10)
    cta: str = Field(default="Descubre Alchify", min_length=1, max_length=120)
    language: str = "es-ES"
    duration_seconds: int = Field(default=24, ge=8, le=60)
    speech_mode: Literal["voiceover", "native_dialogue", "lipsync"] = "voiceover"
    voice: VoiceDirection = Field(default_factory=VoiceDirection)
    scene_voice_overrides: dict[str, VoiceDirection] = Field(default_factory=dict)
    asset_refs: list[AssetReference] = Field(default_factory=list)
    budget: BudgetPolicy = Field(default_factory=BudgetPolicy)

    @model_validator(mode="after")
    def supported_mode(self):
        if self.speech_mode != "voiceover":
            raise ValueError("Este MVP implementa voiceover; native_dialogue y lipsync aún no están disponibles")
        return self


class ScriptBlock(Record):
    id: str
    purpose: Literal["hook", "problem", "solution", "proof", "demonstration", "benefit", "cta"]
    text: str = Field(min_length=1, max_length=300)
    action: str = Field(min_length=1, max_length=500)


class Script(Record):
    blocks: list[ScriptBlock] = Field(min_length=2, max_length=12)

    @model_validator(mode="after")
    def unique_blocks(self):
        if len({b.id for b in self.blocks}) != len(self.blocks):
            raise ValueError("IDs de bloque duplicados")
        return self


class VoiceSegment(Record):
    id: str
    text: str
    start_sample: int = Field(ge=0)
    end_sample: int = Field(gt=0)

    @model_validator(mode="after")
    def positive(self):
        if self.end_sample <= self.start_sample:
            raise ValueError("Segmento de voz vacío")
        return self


class VoiceTrack(Record):
    ref: AssetReference
    sample_rate: int = Field(default=48000, gt=0)
    sample_count: int = Field(gt=0)
    provider: str
    voice_id: str
    direction: VoiceDirection
    segments: list[VoiceSegment]

    @model_validator(mode="after")
    def contiguous(self):
        cursor = 0
        for s in self.segments:
            if s.start_sample != cursor:
                raise ValueError("La voz debe cubrirse sin huecos ni solapamientos")
            cursor = s.end_sample
        if cursor != self.sample_count:
            raise ValueError("Los segmentos no cubren el audio")
        return self


class ModelRequirements(Record):
    operation: Literal["text_to_video", "image_to_video"] = "image_to_video"
    identity_critical: bool = False
    first_frame: bool = True
    last_frame: bool = False
    subject_reference_images: int = Field(default=0, ge=0)
    reference_images: int = Field(default=0, ge=0)
    native_audio: bool = False
    duration_seconds: float = Field(gt=0, le=8)
    resolution: Literal["720p", "1080p"] = "720p"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    quality_tier: Literal["draft", "standard", "final"] = "standard"


class QAEvaluation(Record):
    evaluator: str
    scores: dict[str, float]
    confidence: float = Field(ge=0, le=1)
    hard_failures: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def range_check(self):
        if not self.scores or any(not 0 <= s <= 1 for s in self.scores.values()):
            raise ValueError("QA requiere puntuaciones entre 0 y 1")
        return self

    @property
    def accepted(self) -> bool:
        return not self.hard_failures and self.confidence >= .75 and min(self.scores.values()) >= .8


class GenerationTake(Record):
    id: str = Field(default_factory=uid)
    provider: str
    model: str
    operation_id: str
    prompt: str
    inputs: list[AssetReference]
    output: AssetReference
    estimated_microusd: int = Field(ge=0)
    actual_microusd: int | None = Field(default=None, ge=0)
    latency_seconds: float = Field(ge=0)
    qa: QAEvaluation


class Scene(Record):
    id: str
    purpose: str
    voice_segment_id: str
    actor_id: str | None = None
    location: str = "restaurant service area"
    action: str
    shot_type: str = "medium shot"
    camera_motion: str = "subtle handheld"
    lighting: str = "warm practical restaurant lighting"
    style: str = "natural phone-camera footage, realistic skin and hair"
    requirements: ModelRequirements
    refs: list[AssetReference] = Field(default_factory=list)
    storyboard: AssetReference | None = None
    storyboard_qa: QAEvaluation | None = None
    takes: list[GenerationTake] = Field(default_factory=list)
    selected_take_id: str | None = None
    model_override: str | None = None
    voice_override: VoiceDirection | None = None


class ShotPlan(Record):
    scenes: list[Scene]
    fps: int = 24


class GenerationRequest(Record):
    id: str
    scene: Scene
    model: str
    prompt: str
    duration_seconds: int
    attempt: int = Field(ge=0)


class TimelineClip(Record):
    scene_id: str
    ref: AssetReference
    start_frame: int = Field(ge=0)
    duration_frames: int = Field(gt=0)
    trim_start_frame: int = Field(default=0, ge=0)
    caption: str


class Timeline(Record):
    fps: int = Field(default=24, ge=1)
    width: int = 1080
    height: int = 1920
    duration_frames: int = Field(gt=0)
    clips: list[TimelineClip]
    voice: AssetReference
    cta: str
    music: AssetReference | None = None
    brand: AssetReference | None = None
    ui: AssetReference | None = None

    @model_validator(mode="after")
    def coverage(self):
        cursor = 0
        for c in self.clips:
            if c.start_frame != cursor:
                raise ValueError("Timeline con huecos o solapamientos")
            cursor += c.duration_frames
        if cursor != self.duration_frames:
            raise ValueError("Duración de timeline inconsistente")
        return self


class RenderOutput(Record):
    ref: AssetReference
    manifest_sha256: str
    engine: str
    qa: QAEvaluation


class SimpleClipRequest(Record):
    provider: Literal["fixture", "vertex"] = "fixture"
    model: str
    prompt: str = Field(min_length=3, max_length=4000)
    instructions: str = Field(default="", max_length=2000)
    duration_seconds: Literal[4, 6, 8] = 4
    resolution: Literal["720p", "1080p"] = "720p"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    first_frame: AssetReference | None = None
    last_frame: AssetReference | None = None
    native_audio: bool = True
    max_microusd: int = Field(default=0, ge=0)


class SimpleClip(Record):
    id: str = Field(default_factory=uid)
    status: Literal["submitting", "generating", "completed", "failed"]
    request: SimpleClipRequest
    model: str
    estimated_microusd: int = Field(ge=0)
    created_at: float = Field(ge=0)
    operation: dict | None = None
    output: AssetReference | None = None
    error: str | None = None


class VideoProject(Record):
    schema_version: Literal[1] = 1
    id: str = Field(default_factory=uid)
    revision: int = 1
    mode: Literal["fixture", "vertex"] = "fixture"
    status: str = "draft"
    brief: CreativeBrief
    script: Script | None = None
    voice: VoiceTrack | None = None
    plan: ShotPlan | None = None
    timeline: Timeline | None = None
    render: RenderOutput | None = None
