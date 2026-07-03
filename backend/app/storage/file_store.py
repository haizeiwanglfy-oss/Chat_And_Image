"""Storage layer for workflows, skills, presets, and sessions."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from app.config import settings
from app.models.schemas import (
    ComfyUIBackend,
    PresetConfig,
    PresetMeta,
    SkillConfig,
    SkillMeta,
    WorkflowConfig,
    WorkflowMeta,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class WorkflowStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.workflows_dir

    def _path(self, workflow_id: str) -> Path:
        return self.base_dir / f"{workflow_id}.json"

    def list_all(self) -> list[WorkflowMeta]:
        items: list[WorkflowMeta] = []
        for path in sorted(self.base_dir.glob("*.json")):
            data = _read_json(path)
            items.append(WorkflowMeta.model_validate(data["meta"]))
        return items

    def get(self, workflow_id: str) -> WorkflowConfig | None:
        path = self._path(workflow_id)
        if not path.exists():
            return None
        return WorkflowConfig.model_validate(_read_json(path))

    def save(self, config: WorkflowConfig) -> WorkflowConfig:
        config.meta.updated_at = _now()
        if not config.meta.created_at:
            config.meta.created_at = config.meta.updated_at
        _write_json(self._path(config.meta.id), config.model_dump())
        return config

    def delete(self, workflow_id: str) -> bool:
        path = self._path(workflow_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def create_from_api_json(
        self,
        name: str,
        api_json: dict[str, Any],
        description: str = "",
    ) -> WorkflowConfig:
        workflow_id = str(uuid.uuid4())[:8]
        config = WorkflowConfig(
            meta=WorkflowMeta(
                id=workflow_id,
                name=name,
                description=description,
                created_at=_now(),
                updated_at=_now(),
            ),
            base_workflow=api_json,
        )
        return self.save(config)


class SkillStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.skills_dir

    def _meta_path(self, skill_id: str) -> Path:
        return self.base_dir / f"{skill_id}.yaml"

    def _content_path(self, filename: str) -> Path:
        return self.base_dir / filename

    def list_all(self) -> list[SkillMeta]:
        items: list[SkillMeta] = []
        for path in sorted(self.base_dir.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            items.append(SkillMeta.model_validate(data["meta"]))
        return items

    def get(self, skill_id: str) -> SkillConfig | None:
        meta_path = self._meta_path(skill_id)
        if not meta_path.exists():
            return None
        data = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
        meta = SkillMeta.model_validate(data["meta"])
        content_path = self._content_path(meta.filename)
        content = content_path.read_text(encoding="utf-8") if content_path.exists() else ""
        return SkillConfig(meta=meta, content=content)

    def save(self, meta: SkillMeta, content: str) -> SkillConfig:
        meta.updated_at = _now()
        if not meta.created_at:
            meta.created_at = meta.updated_at
        if not meta.filename:
            meta.filename = f"{meta.id}.md"
        content_path = self._content_path(meta.filename)
        content_path.write_text(content, encoding="utf-8")
        self._meta_path(meta.id).write_text(
            yaml.safe_dump({"meta": meta.model_dump()}, allow_unicode=True),
            encoding="utf-8",
        )
        return SkillConfig(meta=meta, content=content)

    def delete(self, skill_id: str) -> bool:
        config = self.get(skill_id)
        if not config:
            return False
        self._meta_path(skill_id).unlink(missing_ok=True)
        self._content_path(config.meta.filename).unlink(missing_ok=True)
        return True


class PresetStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.presets_dir

    def _path(self, preset_id: str) -> Path:
        return self.base_dir / f"{preset_id}.yaml"

    def list_all(self) -> list[PresetMeta]:
        items: list[PresetMeta] = []
        for path in sorted(self.base_dir.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            items.append(PresetMeta.model_validate(data["meta"]))
        return items

    def get(self, preset_id: str) -> PresetConfig | None:
        path = self._path(preset_id)
        if not path.exists():
            return None
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return PresetConfig.model_validate(data)

    def save(self, config: PresetConfig) -> PresetConfig:
        config.meta.updated_at = _now()
        if not config.meta.created_at:
            config.meta.created_at = config.meta.updated_at
        self._path(config.meta.id).write_text(
            yaml.safe_dump(config.model_dump(), allow_unicode=True),
            encoding="utf-8",
        )
        return config

    def delete(self, preset_id: str) -> bool:
        path = self._path(preset_id)
        if path.exists():
            path.unlink()
            return True
        return False


class BackendStore:
    """Simple JSON file store for ComfyUI backends."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (settings.data_dir / "backends.json")

    def _load(self) -> list[ComfyUIBackend]:
        if not self.path.exists():
            default = ComfyUIBackend(
                id=settings.default_comfyui_backend_id,
                name="Local ComfyUI",
                base_url=settings.default_comfyui_url,
            )
            self._save([default])
            return [default]
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return [ComfyUIBackend.model_validate(item) for item in data]

    def _save(self, backends: list[ComfyUIBackend]) -> None:
        self.path.write_text(
            json.dumps([b.model_dump() for b in backends], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def list_all(self) -> list[ComfyUIBackend]:
        return self._load()

    def get(self, backend_id: str) -> ComfyUIBackend | None:
        return next((b for b in self._load() if b.id == backend_id), None)

    def save(self, backend: ComfyUIBackend) -> ComfyUIBackend:
        backends = self._load()
        idx = next((i for i, b in enumerate(backends) if b.id == backend.id), None)
        if idx is not None:
            backends[idx] = backend
        else:
            backends.append(backend)
        self._save(backends)
        return backend

    def delete(self, backend_id: str) -> bool:
        backends = [b for b in self._load() if b.id != backend_id]
        if len(backends) == len(self._load()):
            return False
        self._save(backends)
        return True


workflow_store = WorkflowStore()
skill_store = SkillStore()
preset_store = PresetStore()
backend_store = BackendStore()
