"""REST API routes."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.config import settings
from app.models.schemas import (
    ComfyUIBackend,
    LLMEditableParam,
    LLMProviderConfig,
    PresetConfig,
    PresetMeta,
    SkillMeta,
    WorkflowConfig,
    WorkflowMeta,
)
from app.services.agent_service import agent_service
from app.services.comfyui_client import ComfyUIClient
from app.services.backend_utils import is_runninghub_backend
from app.services.runninghub_client import RunningHubClient
from app.services.llm_models import LLMModelsError, fetch_models
from app.services.task_queue import task_queue
from app.services.workflow_engine import build_tool_schema, parse_workflow_inputs
from app.services.duck_decode import (
    DuckDecodeResult,
    decode_duck_file,
    extract_duck_password_from_workflow,
)
from app.storage.user_settings import user_settings_store
from app.storage.chat_store import chat_store
from app.storage.file_store import backend_store, preset_store, skill_store, workflow_store

router = APIRouter()


# --- Workflows ---


class ImportWorkflowRequest(BaseModel):
    name: str
    description: str = ""
    api_json: dict[str, Any]


class UpdateWorkflowParamsRequest(BaseModel):
    llm_editable_params: list[LLMEditableParam]
    locked_defaults: dict[str, Any] = Field(default_factory=dict)


@router.get("/workflows")
def list_workflows() -> list[WorkflowMeta]:
    return workflow_store.list_all()


@router.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str) -> WorkflowConfig:
    wf = workflow_store.get(workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return wf


@router.post("/workflows/import")
def import_workflow(body: ImportWorkflowRequest) -> WorkflowConfig:
    return workflow_store.create_from_api_json(body.name, body.api_json, body.description)


@router.post("/workflows/import-file")
async def import_workflow_file(
    file: UploadFile = File(...),
    name: str = "",
    description: str = "",
) -> WorkflowConfig:
    content = await file.read()
    api_json = json.loads(content)
    wf_name = name or (file.filename or "Imported Workflow").replace(".json", "")
    return workflow_store.create_from_api_json(wf_name, api_json, description)


@router.get("/workflows/{workflow_id}/parse-inputs")
def parse_inputs(workflow_id: str) -> list[dict[str, Any]]:
    wf = workflow_store.get(workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return [i.model_dump() for i in parse_workflow_inputs(wf.base_workflow)]


@router.put("/workflows/{workflow_id}/llm-params")
def update_llm_params(workflow_id: str, body: UpdateWorkflowParamsRequest) -> WorkflowConfig:
    wf = workflow_store.get(workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    wf.llm_editable_params = body.llm_editable_params
    wf.locked_defaults = body.locked_defaults
    return workflow_store.save(wf)


@router.get("/workflows/{workflow_id}/tool-schema")
def get_tool_schema(workflow_id: str) -> dict[str, Any]:
    wf = workflow_store.get(workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return build_tool_schema(wf.meta.id, wf.meta.name, wf.meta.description, wf.llm_editable_params)


@router.delete("/workflows/{workflow_id}")
def delete_workflow(workflow_id: str) -> dict[str, bool]:
    return {"ok": workflow_store.delete(workflow_id)}


# --- Skills ---


class CreateSkillRequest(BaseModel):
    name: str
    description: str = ""
    content: str


@router.get("/skills")
def list_skills() -> list[SkillMeta]:
    return skill_store.list_all()


@router.get("/skills/{skill_id}")
def get_skill(skill_id: str):
    skill = skill_store.get(skill_id)
    if not skill:
        raise HTTPException(404, "Skill not found")
    return skill


@router.post("/skills")
def create_skill(body: CreateSkillRequest):
    skill_id = str(uuid.uuid4())[:8]
    meta = SkillMeta(id=skill_id, name=body.name, description=body.description, filename=f"{skill_id}.md")
    return skill_store.save(meta, body.content)


@router.post("/skills/upload")
async def upload_skill(file: UploadFile = File(...), name: str = "", description: str = ""):
    content = (await file.read()).decode("utf-8")
    skill_id = str(uuid.uuid4())[:8]
    skill_name = name or (file.filename or "Skill").replace(".md", "")
    meta = SkillMeta(id=skill_id, name=skill_name, description=description, filename=file.filename or f"{skill_id}.md")
    return skill_store.save(meta, content)


@router.put("/skills/{skill_id}")
def update_skill(skill_id: str, body: CreateSkillRequest):
    existing = skill_store.get(skill_id)
    if not existing:
        raise HTTPException(404, "Skill not found")
    meta = existing.meta
    meta.name = body.name
    meta.description = body.description
    return skill_store.save(meta, body.content)


@router.delete("/skills/{skill_id}")
def delete_skill(skill_id: str) -> dict[str, bool]:
    return {"ok": skill_store.delete(skill_id)}


# --- Presets ---


@router.get("/presets")
def list_presets() -> list[PresetMeta]:
    return preset_store.list_all()


@router.get("/presets/{preset_id}")
def get_preset(preset_id: str) -> PresetConfig:
    preset = preset_store.get(preset_id)
    if not preset:
        raise HTTPException(404, "Preset not found")
    return preset


@router.post("/presets")
def create_preset(config: PresetConfig) -> PresetConfig:
    if not config.meta.id:
        config.meta.id = str(uuid.uuid4())[:8]
    return preset_store.save(config)


@router.put("/presets/{preset_id}")
def update_preset(preset_id: str, config: PresetConfig) -> PresetConfig:
    if preset_store.get(preset_id) is None:
        raise HTTPException(404, "Preset not found")
    config.meta.id = preset_id
    return preset_store.save(config)


@router.delete("/presets/{preset_id}")
def delete_preset(preset_id: str) -> dict[str, bool]:
    return {"ok": preset_store.delete(preset_id)}


# --- LLM ---


class FetchModelsRequest(BaseModel):
    provider: str
    api_key: str | None = None
    base_url: str | None = None


@router.post("/llm/models")
async def list_llm_models(body: FetchModelsRequest):
    try:
        models = await fetch_models(body.provider, body.api_key, body.base_url)
        return {"models": models}
    except LLMModelsError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"拉取模型失败: {e}") from e


# --- ComfyUI Backends ---


@router.get("/backends")
def list_backends() -> list[ComfyUIBackend]:
    return backend_store.list_all()


@router.post("/backends")
def create_backend(backend: ComfyUIBackend) -> ComfyUIBackend:
    return backend_store.save(backend)


@router.put("/backends/{backend_id}")
def update_backend(backend_id: str, backend: ComfyUIBackend) -> ComfyUIBackend:
    backend.id = backend_id
    return backend_store.save(backend)


@router.delete("/backends/{backend_id}")
def delete_backend(backend_id: str) -> dict[str, bool]:
    return {"ok": backend_store.delete(backend_id)}


@router.get("/backends/{backend_id}/health")
async def backend_health(backend_id: str) -> dict[str, Any]:
    backend = backend_store.get(backend_id)
    if not backend:
        raise HTTPException(404, "Backend not found")
    if is_runninghub_backend(backend):
        client = RunningHubClient(backend)
        try:
            return await client.health_check()
        finally:
            await client.close()
    client = ComfyUIClient(backend)
    try:
        return await client.health_check()
    finally:
        await client.close()


@router.post("/backends/test")
async def test_backend(backend: ComfyUIBackend) -> dict[str, Any]:
    """Test connection using the provided config (no need to save first)."""
    if is_runninghub_backend(backend):
        client = RunningHubClient(backend)
        try:
            return await client.health_check()
        finally:
            await client.close()
    client = ComfyUIClient(backend)
    try:
        return await client.health_check()
    finally:
        await client.close()


# --- Image Tasks ---


class SubmitTaskRequest(BaseModel):
    workflow_id: str
    params: dict[str, Any]
    backend_id: str | None = None


@router.get("/tasks")
def list_tasks():
    return [t.model_dump() for t in task_queue.list_tasks()]


@router.get("/tasks/{task_id}")
def get_task(task_id: str):
    task = task_queue.get_task(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    return task


@router.post("/tasks")
async def submit_task(body: SubmitTaskRequest):
    task = await task_queue.submit(body.workflow_id, body.params, body.backend_id)
    return task


# --- Chat ---


class ChatRequest(BaseModel):
    messages: list[dict[str, Any]]
    preset_id: str | None = None


@router.post("/chat")
async def chat(body: ChatRequest):
    from app.models.schemas import ChatMessage
    import logging

    log = logging.getLogger(__name__)
    try:
        messages = [ChatMessage.model_validate(m) for m in body.messages]
        return await agent_service.run_turn(messages, body.preset_id)
    except Exception as e:
        log.exception("Chat failed")
        raise HTTPException(500, f"聊天失败: {e}") from e


# --- Chat Sessions ---


class CreateSessionRequest(BaseModel):
    preset_id: str | None = None
    title: str = "新对话"


class UpdateSessionRequest(BaseModel):
    title: str | None = None
    preset_id: str | None = None
    messages: list[dict[str, Any]] | None = None


@router.get("/sessions")
def list_sessions():
    return chat_store.list_sessions()


@router.post("/sessions")
def create_session(body: CreateSessionRequest):
    return chat_store.create_session(preset_id=body.preset_id, title=body.title)


@router.get("/sessions/{session_id}")
def get_session(session_id: str):
    session = chat_store.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return session


@router.put("/sessions/{session_id}")
def update_session(session_id: str, body: UpdateSessionRequest):
    from app.models.schemas import ChatMessage

    session = chat_store.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    if body.title is not None:
        session.title = body.title.strip() or "新对话"
    if body.preset_id is not None:
        session.preset_id = body.preset_id
    if body.messages is not None:
        session.messages = [ChatMessage.model_validate(m) for m in body.messages]
        if session.title == "新对话" and session.messages:
            first_user = next((m for m in session.messages if m.role == "user"), None)
            if first_user:
                from app.storage.chat_store import _title_from_message
                session.title = _title_from_message(first_user.content)

    return chat_store.save_session(session)


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    if not chat_store.delete_session(session_id):
        raise HTTPException(404, "Session not found")
    return {"ok": True}


# --- Uploads ---


@router.post("/uploads")
async def upload_file(file: UploadFile = File(...)) -> dict[str, str]:
    ext = Path(file.filename or "file").suffix or ".png"
    file_id = f"{uuid.uuid4().hex[:12]}{ext}"
    dest = settings.uploads_dir / file_id
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"id": file_id, "path": f"uploads/{file_id}"}


@router.get("/files/{file_path:path}")
def serve_file(file_path: str):
    from fastapi.responses import FileResponse

    full = settings.data_dir / file_path
    if not full.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(full)


# --- User settings & file export ---


class UserSettingsUpdate(BaseModel):
    image_save_dir: str | None = None
    auto_duck_decode: bool | None = None


class DuckDecodeRequest(BaseModel):
    path: str
    password: str = ""
    task_id: str | None = None


class ExportFileRequest(BaseModel):
    path: str = Field(description="Relative path under data dir, e.g. uploads/outputs/...")
    dest_dir: str | None = Field(default=None, description="Override save folder")


def _unique_dest(dest_dir: Path, filename: str) -> Path:
    dest = dest_dir / filename
    if not dest.exists():
        return dest
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    n = 1
    while True:
        candidate = dest_dir / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


@router.get("/settings")
def get_user_settings() -> dict[str, Any]:
    return user_settings_store.get_all()


@router.put("/settings")
def update_user_settings(body: UserSettingsUpdate) -> dict[str, Any]:
    if body.image_save_dir is not None:
        user_settings_store.set_image_save_dir(body.image_save_dir or None)
    if body.auto_duck_decode is not None:
        user_settings_store.set_auto_duck_decode(body.auto_duck_decode)
    return user_settings_store.get_all()


@router.post("/files/export")
def export_file(body: ExportFileRequest) -> dict[str, str]:
    src = (settings.data_dir / body.path).resolve()
    data_root = settings.data_dir.resolve()
    if not str(src).startswith(str(data_root)):
        raise HTTPException(400, "Invalid file path")
    if not src.is_file():
        raise HTTPException(404, "File not found")

    dest_dir_raw = body.dest_dir or user_settings_store.get_image_save_dir()
    if not dest_dir_raw:
        raise HTTPException(400, "请先设置图片保存文件夹")

    dest_dir = Path(dest_dir_raw).expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = _unique_dest(dest_dir, src.name)
    shutil.copy2(src, dest)
    return {"saved_path": str(dest), "filename": dest.name}


@router.post("/files/duck-decode")
def duck_decode_file(body: DuckDecodeRequest) -> dict[str, Any]:
    password = body.password
    if body.task_id:
        task = task_queue.get_task(body.task_id)
        if task:
            wf = workflow_store.get(task.workflow_id)
            if wf and not password:
                password = extract_duck_password_from_workflow(wf.base_workflow)

    result: DuckDecodeResult = decode_duck_file(body.path, password)
    if not result.success:
        raise HTTPException(400, result.error or "解码失败")

    if body.task_id and result.relative_path:
        task = task_queue.get_task(body.task_id)
        if task:
            task.decoded_images[body.path] = result.relative_path

    return {
        "ok": True,
        "source_path": result.source_path,
        "decoded_path": result.relative_path,
        "media_type": result.media_type,
    }
