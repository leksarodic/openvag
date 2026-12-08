from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any


class SessionStore:
    """Local, append-only session log. No network access."""

    def __init__(self, base_dir: Path | None = None):
        root = base_dir or Path.home() / ".openvag" / "sessions"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.path = root / stamp
        self.path.mkdir(parents=True, exist_ok=True)
        self.events_path = self.path / "events.jsonl"
        self.meta_path = self.path / "session.json"
        self._write_meta({})
        self._events = 0

    def _write_meta(self, extra: dict[str, Any]) -> None:
        meta = {
            "created": datetime.now().isoformat(timespec="seconds"),
            "tool": "OpenVAG desktop",
            "verified_on_vehicle": False,
        }
        meta.update(extra)
        self.meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def log(self, kind: str, payload: dict[str, Any]) -> None:
        record = {
            "ts": datetime.now().isoformat(timespec="milliseconds"),
            "kind": kind,
            **payload,
        }
        with open(self.events_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._events += 1

    def set_metadata(self, extra: dict[str, Any]) -> None:
        self._write_meta(extra)

    def save_json(self, name: str, data: Any) -> Path:
        path = self.path / name
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def save_text(self, name: str, text: str) -> Path:
        path = self.path / name
        path.write_text(text, encoding="utf-8")
        return path
