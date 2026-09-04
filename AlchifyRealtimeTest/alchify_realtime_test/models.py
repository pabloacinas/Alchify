from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RestaurantProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=160)
    restaurant_id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    api_url: str = Field(min_length=1)
    assets_dir: str = Field(min_length=1)


class SchedulePeriod(BaseModel):
    weekday: int = Field(ge=0, le=6)
    period_type: Literal["opening", "kitchen"]
    start_time: str
    end_time: str


class ScheduleException(BaseModel):
    service_date: str
    period_type: Literal["opening", "kitchen"]
    closed: bool
    start_time: str | None = None
    end_time: str | None = None


class Location(BaseModel):
    id: str
    nombre: str


class Table(BaseModel):
    id: int
    ubicacion_id: str
    capacidad: int = Field(ge=1)
    activa: bool = True


class RestaurantSnapshot(BaseModel):
    timezone: str
    periods: list[SchedulePeriod]
    exceptions: list[ScheduleException]
    locations: list[Location]
    tables: list[Table]


class TestIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    persona: str
    goal: str
    behavior: str
    requires_existing_reservation: bool = False
    opening_message: str
    success_description: str


class AgentTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str
    end_session: bool = False
    reason: str = ""


class ReviewIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal["low", "medium", "high"]
    category: str
    evidence: str
    description: str


class QualitativeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    issues: list[ReviewIssue] = Field(default_factory=list)


@dataclass
class ToolEvent:
    name: str
    arguments: dict[str, Any]
    response: Any


@dataclass
class WhatsAppEvent:
    message_sid: str
    intent: str | None
    duplicate: bool
    response: Any
    reservation_id: int | None = None
    selection_source: str | None = None


@dataclass
class TranscriptTurn:
    role: Literal["user", "assistant"]
    text: str


@dataclass
class Issue:
    severity: Literal["low", "medium", "high"]
    category: str
    description: str
    evidence: str
    source: Literal["deterministic", "ai_observation"] = "deterministic"


@dataclass
class SessionResult:
    number: int
    intent: dict[str, Any]
    channel: Literal["voice", "whatsapp"] = "voice"
    simulated_phone: str = "600123123"
    transcript: list[TranscriptTurn] = field(default_factory=list)
    tools: list[ToolEvent] = field(default_factory=list)
    whatsapp_events: list[WhatsAppEvent] = field(default_factory=list)
    database_before: list[dict[str, Any]] = field(default_factory=list)
    database_after: list[dict[str, Any]] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    status: str = "running"
    error: str | None = None
    usage: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
