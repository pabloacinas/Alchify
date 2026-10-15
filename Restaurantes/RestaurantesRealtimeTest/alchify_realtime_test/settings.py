from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

from .models import RestaurantProfile


PROJECT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_DIR.parent
BACKEND_DIR = REPO_ROOT / "RestaurantesBackend"


@dataclass(frozen=True)
class Settings:
    gcp_project_id: str
    test_agent_model: str
    test_agent_location: str
    live_model: str
    live_location: str
    live_voice: str
    database_url: str
    max_turns: int
    session_timeout_seconds: int

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv(PROJECT_DIR / ".env", override=False)
        return cls(
            gcp_project_id=os.getenv("GCP_PROJECT_ID", "alchify").strip(),
            test_agent_model=os.getenv("TEST_AGENT_MODEL", "gemini-3.7-flash").strip(),
            test_agent_location=os.getenv("TEST_AGENT_LOCATION", "global").strip(),
            live_model=os.getenv("GEMINI_LIVE_MODEL", "gemini-live-2.5-flash-native-audio").strip(),
            live_location=os.getenv("GEMINI_LIVE_LOCATION", "europe-southwest1").strip(),
            live_voice=os.getenv("GEMINI_LIVE_VOICE", "Kore").strip(),
            database_url=os.getenv(
                "TEST_DATABASE_URL",
                "postgresql+psycopg://alchify_test:alchify_test@localhost:55433/alchify_realtime_test",
            ).strip(),
            max_turns=int(os.getenv("MAX_TURNS_PER_SESSION", "12")),
            session_timeout_seconds=int(os.getenv("SESSION_TIMEOUT_SECONDS", "120")),
        )

    def validate(self) -> None:
        if not self.gcp_project_id:
            raise RuntimeError("GCP_PROJECT_ID no puede estar vacío.")
        parsed = urlparse(self.database_url.replace("postgresql+psycopg", "postgresql", 1))
        database_name = parsed.path.lstrip("/").lower()
        if not any(marker in database_name for marker in ("test", "pytest")):
            raise RuntimeError("La base debe contener 'test' o 'pytest' en el nombre.")
        if (parsed.hostname or "").lower() not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError("TEST_DATABASE_URL debe apuntar a PostgreSQL local.")
        if self.max_turns < 1 or self.session_timeout_seconds < 10:
            raise RuntimeError("Los límites de sesión no son válidos.")

    def configure_backend_environment(self, profile: RestaurantProfile, *, channel: str = "voice") -> None:
        assets = Path(profile.assets_dir)
        if not assets.is_absolute():
            assets = (PROJECT_DIR / assets).resolve()
        if not assets.is_dir():
            raise RuntimeError(f"No existe la carpeta de assets: {assets}")
        values = {
            "APP_ENV": "development",
            "DATABASE_URL": self.database_url,
            "RESTAURANT_ID": profile.restaurant_id,
            "RESTAURANT_ASSETS_DIR": str(assets),
            "RESTAURANT_ASSETS_BUCKET": "",
            "GCP_PROJECT_ID": self.gcp_project_id,
            "GEMINI_TEXT_LOCATION": self.test_agent_location,
            "GEMINI_LIVE_LOCATION": self.live_location,
            "GEMINI_LIVE_MODEL": self.live_model,
            "GEMINI_LIVE_VOICE": self.live_voice,
            "SMS_ENABLED": "false",
            "WHATSAPP_ENABLED": "false",
            "WHATSAPP_CHATBOT_ENABLED": "true" if channel == "whatsapp" else "false",
            "CALL_TRANSFER_ENABLED": "false",
            "TWILIO_TRANSFER_PHONE_NUMBER": "",
            "MESSAGE_CHANNEL": "sms",
            "DEBUG_RESERVAS": "false",
            "LOG_CALL_CONTENT": "false",
        }
        os.environ.update(values)
