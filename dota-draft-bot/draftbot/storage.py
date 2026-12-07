"""Tiny JSON store for per-Telegram-user settings."""
from __future__ import annotations

import json
import os
from pathlib import Path


class Storage:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text("utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    def get(self, user_id: int) -> dict:
        return dict(self._load().get(str(user_id), {}))

    def set(self, user_id: int, **values) -> None:
        data = self._load()
        data.setdefault(str(user_id), {}).update(values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), "utf-8")
        os.replace(tmp, self.path)
