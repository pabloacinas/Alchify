from dataclasses import dataclass, field
from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    root: Path = field(default_factory=lambda: Path(os.getenv("STUDIO_DATA_DIR", ".studio")).resolve())
    database_url: str = field(default_factory=lambda: os.getenv("STUDIO_DATABASE_URL", ""))
    api_token: str = field(default_factory=lambda: os.getenv("STUDIO_API_TOKEN", ""))
    gcp_project: str = field(default_factory=lambda: os.getenv("STUDIO_GCP_PROJECT", "alchify"))
    video_location: str = field(default_factory=lambda: os.getenv("STUDIO_VIDEO_LOCATION", "us-central1"))
    image_model: str = field(default_factory=lambda: os.getenv("STUDIO_IMAGE_MODEL", "gemini-3.1-flash-image"))
    text_model: str = field(default_factory=lambda: os.getenv("STUDIO_TEXT_MODEL", "gemini-3.5-flash-lite"))
    tts_model: str = field(default_factory=lambda: os.getenv("STUDIO_TTS_MODEL", "gemini-3.1-flash-tts-preview"))
    tts_location: str = field(default_factory=lambda: os.getenv("STUDIO_TTS_LOCATION", "global"))
    tts_voice: str = field(default_factory=lambda: os.getenv("STUDIO_TTS_VOICE", "Kore"))
    bucket: str = field(default_factory=lambda: os.getenv("STUDIO_GCS_BUCKET", ""))
    allow_paid: bool = field(default_factory=lambda: os.getenv("STUDIO_ALLOW_PAID", "0") == "1")
    registry_path: Path = field(default_factory=lambda: Path(os.getenv("STUDIO_REGISTRY_PATH", "config/models.json")))
    render_engine: str = field(default_factory=lambda: os.getenv("STUDIO_RENDER_ENGINE", "ffmpeg"))

    def __post_init__(self):
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.database_url:
            self.database_url = "sqlite:///" + (self.root / "studio.db").as_posix()