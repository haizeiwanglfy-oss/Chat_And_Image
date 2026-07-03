"""Persistent user preferences (save folder, etc.)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import settings


class UserSettingsStore:
    def __init__(self) -> None:
        self._path = settings.data_dir / "user_settings.json"

    def _load(self) -> dict[str, Any]:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _save(self, data: dict[str, Any]) -> None:
        self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_all(self) -> dict[str, Any]:
        return self._load()

    def get_image_save_dir(self) -> str | None:
        value = self._load().get("image_save_dir")
        return str(value) if value else None

    def set_image_save_dir(self, path: str | None) -> dict[str, Any]:
        data = self._load()
        if path:
            data["image_save_dir"] = path
        else:
            data.pop("image_save_dir", None)
        self._save(data)
        return data

    def get_auto_duck_decode(self) -> bool:
        return bool(self._load().get("auto_duck_decode", False))

    def set_auto_duck_decode(self, enabled: bool) -> dict[str, Any]:
        data = self._load()
        data["auto_duck_decode"] = enabled
        self._save(data)
        return data


user_settings_store = UserSettingsStore()
