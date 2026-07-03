from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ParamType(str, Enum):
    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    IMAGE = "image"
    ENUM = "enum"


class LLMEditableParam(BaseModel):
    key: str
    label: str
    node_id: str
    field: str = Field(description="Dot path to input field, e.g. inputs.text")
    type: ParamType = ParamType.STRING
    required: bool = False
    default: Any | None = None
    description: str = ""
    llm_hint: str = ""
    min_value: float | None = None
    max_value: float | None = None
    enum_values: list[str] = Field(default_factory=list)


class WorkflowMeta(BaseModel):
    id: str
    name: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class WorkflowConfig(BaseModel):
    meta: WorkflowMeta
    base_workflow: dict[str, Any]
    llm_editable_params: list[LLMEditableParam] = Field(default_factory=list)
    locked_defaults: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional overrides for locked node fields (dot path keys)",
    )


class ParsedWorkflowInput(BaseModel):
    node_id: str
    node_type: str
    field: str
    value: Any
    value_type: str


class ComfyUIBackendType(str, Enum):
    LOCAL = "local"
    CLOUD = "cloud"


class ComfyUIBackend(BaseModel):
    id: str
    name: str
    type: ComfyUIBackendType = ComfyUIBackendType.LOCAL
    base_url: str
    api_key: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True


class SkillMeta(BaseModel):
    id: str
    name: str
    description: str = ""
    filename: str
    created_at: str = ""
    updated_at: str = ""


class SkillConfig(BaseModel):
    meta: SkillMeta
    content: str


class LLMProviderConfig(BaseModel):
    provider: str
    model: str
    api_key: str | None = None
    base_url: str | None = None
    temperature: float = 0.7
    max_tokens: int | None = None


class PresetMeta(BaseModel):
    id: str
    name: str
    description: str = ""
    created_at: str = ""
    updated_at: str = ""


class PresetConfig(BaseModel):
    meta: PresetMeta
    llm: LLMProviderConfig
    skill_ids: list[str] = Field(default_factory=list)
    comfyui_backend_id: str | None = None
    default_workflow_id: str | None = None
    allowed_workflow_ids: list[str] = Field(default_factory=list)
    workflow_overrides: dict[str, dict[str, Any]] = Field(default_factory=dict)
    system_prompt_extra: str = ""


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    id: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    image_ids: list[str] = Field(default_factory=list)
    task_ids: list[str] = Field(default_factory=list)


class ChatSession(BaseModel):
    id: str
    title: str = "New Chat"
    preset_id: str | None = None
    messages: list[ChatMessage] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class ImageTaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ImageTask(BaseModel):
    id: str
    workflow_id: str
    backend_id: str
    status: ImageTaskStatus = ImageTaskStatus.QUEUED
    params: dict[str, Any] = Field(default_factory=dict)
    locked_defaults: dict[str, Any] = Field(default_factory=dict)
    prompt_id: str | None = None
    output_images: list[str] = Field(default_factory=list)
    decoded_images: dict[str, str] = Field(
        default_factory=dict,
        description="Map of raw output path -> decoded path",
    )
    error: str | None = None
    created_at: str = ""
    completed_at: str | None = None
    source: Literal["manual", "agent"] = "manual"


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]
