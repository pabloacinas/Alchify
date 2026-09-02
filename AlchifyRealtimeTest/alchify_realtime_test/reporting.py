from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import SessionResult
from .settings import PROJECT_DIR


class RunReporter:
    def __init__(self, root: Path | None = None):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.run_dir = (root or PROJECT_DIR / "runs") / stamp
        self.sessions_dir = self.run_dir / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=False)
        self.results: list[SessionResult] = []

    def write_session(self, result: SessionResult) -> None:
        self.results.append(result)
        path = self.sessions_dir / f"session-{result.number:04d}.json"
        path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        self._write_issues()
        self.write_summary()

    def _write_issues(self) -> None:
        lines = []
        for result in self.results:
            for issue in result.issues:
                payload = {"session": result.number, **issue.__dict__}
                lines.append(json.dumps(payload, ensure_ascii=False, default=str))
        content = "\n".join(lines)
        (self.run_dir / "issues.jsonl").write_text(content + ("\n" if content else ""), encoding="utf-8")

    def write_summary(self, usage: dict[str, int] | None = None) -> None:
        counts = Counter(issue.category for result in self.results for issue in result.issues)
        channels = Counter(result.channel for result in self.results)
        failed = sum(any(issue.source == "deterministic" for issue in result.issues) for result in self.results)
        lines = [
            "# Alchify Realtime Test",
            "",
            f"- Sesiones: {len(self.results)}",
            f"- Sin incidencias: {len(self.results) - failed}",
            f"- Con incidencias: {failed}",
        ]
        if channels:
            lines.append(f"- Canales: `{json.dumps(dict(channels), ensure_ascii=False)}`")
        if usage:
            lines.append(f"- Uso del agente Vertex: `{json.dumps(usage, ensure_ascii=False)}`")
        if counts:
            lines.extend(["", "## Incidencias", ""])
            lines.extend(f"- {category}: {count}" for category, count in counts.most_common())
        lines.extend(["", "Los hallazgos `ai_observation` son observaciones cualitativas y no fallos deterministas.", ""])
        (self.run_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
