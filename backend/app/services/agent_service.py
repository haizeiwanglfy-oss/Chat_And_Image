"""Agent orchestration: preset + skills + workflow tools."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from app.models.schemas import ChatMessage, LLMProviderConfig, PresetConfig
from app.services.llm_router import llm_router
from app.services.task_queue import task_queue
from app.services.workflow_engine import build_tool_schema
from app.storage.file_store import preset_store, skill_store, workflow_store

_REF_IMAGE_RE = re.compile(r"\[参考图:\s*(uploads/\S+)\]")


class AgentService:
    def build_system_prompt(self, preset: PresetConfig | None) -> str:
        parts = [
            "You are a helpful AI assistant with access to ComfyUI image generation workflows.",
            "When the user asks to generate or edit images, use the provided workflow tools.",
            "Only modify parameters exposed in the tool schema — never invent locked settings.",
            "If the user message contains [参考图: uploads/xxx], pass that exact uploads/ path to image-type parameters (e.g. 7_image).",
            "Image editing workflows require a reference image; if missing, ask the user to upload one first.",
        ]

        if preset and preset.system_prompt_extra:
            parts.append(preset.system_prompt_extra)

        if preset:
            for skill_id in preset.skill_ids:
                skill = skill_store.get(skill_id)
                if skill:
                    parts.append(f"\n## Skill: {skill.meta.name}\n{skill.content}")

        return "\n".join(parts)

    def build_tools(self, preset: PresetConfig | None) -> list[dict[str, Any]]:
        workflow_ids: list[str] = []
        if preset:
            if preset.allowed_workflow_ids:
                workflow_ids = preset.allowed_workflow_ids
            elif preset.default_workflow_id:
                workflow_ids = [preset.default_workflow_id]
        else:
            workflow_ids = [w.id for w in workflow_store.list_all()]

        tools: list[dict[str, Any]] = []
        for wf_id in workflow_ids:
            wf = workflow_store.get(wf_id)
            if wf and wf.llm_editable_params:
                tools.append(
                    build_tool_schema(
                        wf.meta.id,
                        wf.meta.name,
                        wf.meta.description,
                        wf.llm_editable_params,
                    )
                )
        return tools

    def resolve_llm_config(self, preset: PresetConfig | None) -> LLMProviderConfig:
        if preset:
            return preset.llm
        return LLMProviderConfig(provider="openai", model="gpt-4o-mini")

    async def run_turn(
        self,
        messages: list[ChatMessage],
        preset_id: str | None = None,
    ) -> dict[str, Any]:
        preset = preset_store.get(preset_id) if preset_id else None
        llm_config = self.resolve_llm_config(preset)
        system_prompt = self.build_system_prompt(preset)
        tools = self.build_tools(preset)

        api_messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in messages:
            entry: dict[str, Any] = {"role": msg.role, "content": msg.content}
            if msg.name:
                entry["name"] = msg.name
            if msg.tool_call_id:
                entry["tool_call_id"] = msg.tool_call_id
            api_messages.append(entry)

        result = await llm_router.chat_with_tools(llm_config, api_messages, tools)

        tool_results: list[dict[str, Any]] = []
        image_tasks: list[str] = []

        for tc in result.get("tool_calls", []):
            task_info = await self._handle_tool_call(tc, preset, messages)
            tool_results.append(task_info["tool_message"])
            if task_info.get("task_id"):
                image_tasks.append(task_info["task_id"])

        return {
            "content": result["content"],
            "tool_calls": result.get("tool_calls", []),
            "tool_results": tool_results,
            "image_task_ids": image_tasks,
        }

    async def _handle_tool_call(
        self,
        tool_call: dict[str, Any],
        preset: PresetConfig | None,
        messages: list[ChatMessage] | None = None,
    ) -> dict[str, Any]:
        name = tool_call["name"]
        args = tool_call["arguments"]
        tool_call_id = tool_call["id"]

        if not name.startswith("run_workflow_"):
            return {
                "tool_message": {
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps({"error": "Unknown tool"}),
                }
            }

        workflow_id = name.replace("run_workflow_", "", 1)
        wf = workflow_store.get(workflow_id)
        if not wf:
            return {
                "tool_message": {
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps({"error": f"Workflow {workflow_id} not found"}),
                }
            }

        allowed_keys = {p.key for p in wf.llm_editable_params}
        filtered = {k: v for k, v in args.items() if k in allowed_keys}

        ref_image = self._extract_reference_image(messages or [])
        if ref_image:
            for p in wf.llm_editable_params:
                if p.type.value == "image" and p.key not in filtered:
                    filtered[p.key] = ref_image

        backend_id = preset.comfyui_backend_id if preset else None
        locked = None
        if preset and workflow_id in preset.workflow_overrides:
            locked = preset.workflow_overrides[workflow_id]

        try:
            task = await task_queue.submit(
                workflow_id=workflow_id,
                params=filtered,
                backend_id=backend_id,
                source="agent",
                locked_defaults=locked,
            )
            return {
                "task_id": task.id,
                "tool_message": {
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps(
                        {
                            "status": "queued",
                            "task_id": task.id,
                            "message": f"Image generation task {task.id} queued.",
                        }
                    ),
                },
            }
        except ValueError as e:
            return {
                "tool_message": {
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps({"error": str(e)}),
                },
            }


    @staticmethod
    def _extract_reference_image(messages: list[ChatMessage]) -> str | None:
        for msg in reversed(messages):
            if msg.role != "user":
                continue
            match = _REF_IMAGE_RE.search(msg.content)
            if match:
                return match.group(1)
        return None


agent_service = AgentService()
