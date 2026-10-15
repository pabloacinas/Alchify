from __future__ import annotations

import json
from pathlib import Path

from .models import RestaurantProfile
from .settings import PROJECT_DIR


class ProfileStore:
    def __init__(self, path: Path | None = None):
        self.path = path or PROJECT_DIR / "profiles.json"

    def load(self) -> list[RestaurantProfile]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [RestaurantProfile.model_validate(item) for item in raw]

    def save(self, profiles: list[RestaurantProfile]) -> None:
        payload = [profile.model_dump() for profile in profiles]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

