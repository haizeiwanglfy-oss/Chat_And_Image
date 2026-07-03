from __future__ import annotations

import logging
import os
import shutil
import sys
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def _meipass() -> Path | None:
    raw = getattr(sys, "_MEIPASS", None)
    return Path(raw) if raw else None


def _resolve_data_dir() -> Path:
    if os.environ.get("CHAT_IMAGE_DATA_DIR"):
        return Path(os.environ["CHAT_IMAGE_DATA_DIR"])
    if _is_frozen():
        appdata = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(appdata) / "ChatAndImage"
    return Path(__file__).resolve().parent.parent.parent / "data"


def resolve_static_dir() -> Path | None:
    """Resolve frontend static files at runtime (safe for PyInstaller one-file)."""
    candidates: list[Path] = []

    if meipass := _meipass():
        candidates.append(meipass / "static")

    if _is_frozen():
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / "static")
        candidates.append(exe_dir / "_internal" / "static")

    backend_root = Path(__file__).resolve().parent.parent
    project_root = backend_root.parent
    candidates.extend(
        [
            backend_root / "static",
            project_root / "data" / "static",
            project_root / "frontend" / "dist",
        ]
    )

    seen: set[str] = set()
    for path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        index = path / "index.html"
        if index.is_file():
            logger.info("Using static dir: %s", path)
            return path

    logger.error("Static dir not found. Checked: %s", [str(c) for c in candidates])
    return None


def _resolve_seed_dir() -> Path | None:
    if meipass := _meipass():
        seed = meipass / "seed_data"
        if seed.exists():
            return seed
    return Path(__file__).resolve().parent.parent.parent.parent / "data"


def seed_user_data(data_dir: Path) -> None:
    seed = _resolve_seed_dir()
    if not seed or not seed.exists():
        return

    for sub in ("skills", "presets", "workflows"):
        src = seed / sub
        dst = data_dir / sub
        if src.exists() and not any(dst.glob("*")):
            shutil.copytree(src, dst, dirs_exist_ok=True)

    backends_seed = seed / "backends.json"
    backends_dst = data_dir / "backends.json"
    if backends_seed.exists() and not backends_dst.exists():
        shutil.copy2(backends_seed, backends_dst)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Chat & Image"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8765
    desktop_mode: bool = False

    data_dir: Path = Path()
    static_dir: Path = Path()
    workflows_dir: Path = Path()
    skills_dir: Path = Path()
    presets_dir: Path = Path()
    uploads_dir: Path = Path()
    db_path: Path = Path()

    default_comfyui_url: str = "http://127.0.0.1:8188"
    default_comfyui_backend_id: str = "local"

    def model_post_init(self, __context) -> None:
        if not self.data_dir or str(self.data_dir) == ".":
            self.data_dir = _resolve_data_dir()
        if not self.static_dir or str(self.static_dir) == ".":
            resolved = resolve_static_dir()
            self.static_dir = resolved if resolved else Path()

        self.workflows_dir = self.data_dir / "workflows"
        self.skills_dir = self.data_dir / "skills"
        self.presets_dir = self.data_dir / "presets"
        self.uploads_dir = self.data_dir / "uploads"
        self.db_path = self.data_dir / "app.db"

        for d in (
            self.data_dir,
            self.workflows_dir,
            self.skills_dir,
            self.presets_dir,
            self.uploads_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        if _is_frozen() or os.environ.get("CHAT_IMAGE_DESKTOP"):
            seed_user_data(self.data_dir)


settings = Settings(
    desktop_mode=bool(os.environ.get("CHAT_IMAGE_DESKTOP")),
)
