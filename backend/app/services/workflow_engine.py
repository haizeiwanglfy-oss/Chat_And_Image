"""Parse ComfyUI API workflow JSON and apply parameter mappings."""

from __future__ import annotations

import copy
import re
from typing import Any

from app.models.schemas import LLMEditableParam, ParsedWorkflowInput, ParamType


def parse_workflow_inputs(api_json: dict[str, Any]) -> list[ParsedWorkflowInput]:
    """Extract editable-looking inputs from a ComfyUI API workflow."""
    results: list[ParsedWorkflowInput] = []
    for node_id, node in api_json.items():
        if not isinstance(node, dict):
            continue
        class_type = node.get("class_type", "Unknown")
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        for field, value in inputs.items():
            if isinstance(value, list):
                continue
            value_type = _infer_type(value)
            results.append(
                ParsedWorkflowInput(
                    node_id=str(node_id),
                    node_type=class_type,
                    field=field,
                    value=value,
                    value_type=value_type,
                )
            )
    return results


def _infer_type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        if re.search(r"\.(png|jpg|jpeg|webp)$", value, re.I):
            return "image"
        return "string"
    return "string"


def _set_nested(obj: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current = obj
    for part in parts[:-1]:
        if part not in current:
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


def _get_nested(obj: dict[str, Any], path: str) -> Any:
    current: Any = obj
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def apply_params(
    base_workflow: dict[str, Any],
    editable_params: list[LLMEditableParam],
    values: dict[str, Any],
    locked_defaults: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deep copy workflow and apply only whitelisted parameter values."""
    workflow = copy.deepcopy(base_workflow)

    if locked_defaults:
        for dot_path, val in locked_defaults.items():
            node_id, _, field_path = dot_path.partition(".")
            if node_id in workflow:
                _set_nested(workflow[node_id], field_path, val)

    param_map = {p.key: p for p in editable_params}

    for key, value in values.items():
        if key not in param_map:
            raise ValueError(f"Parameter '{key}' is not in the LLM editable allowlist")
        param = param_map[key]
        if param.type == ParamType.NUMBER and value is not None:
            value = float(value)
        elif param.type == ParamType.INTEGER and value is not None:
            value = int(value)
        node = workflow.get(param.node_id)
        if node is None:
            raise ValueError(f"Node '{param.node_id}' not found in workflow")
        _set_nested(node, param.field, value)

    return workflow


def build_tool_schema(workflow_id: str, name: str, description: str, params: list[LLMEditableParam]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []

    for p in params:
        prop: dict[str, Any] = {"description": p.description or p.llm_hint or p.label}
        if p.type == ParamType.STRING:
            prop["type"] = "string"
        elif p.type == ParamType.NUMBER:
            prop["type"] = "number"
            if p.min_value is not None:
                prop["minimum"] = p.min_value
            if p.max_value is not None:
                prop["maximum"] = p.max_value
        elif p.type == ParamType.INTEGER:
            prop["type"] = "integer"
            if p.min_value is not None:
                prop["minimum"] = int(p.min_value)
            if p.max_value is not None:
                prop["maximum"] = int(p.max_value)
        elif p.type == ParamType.BOOLEAN:
            prop["type"] = "boolean"
        elif p.type == ParamType.IMAGE:
            prop["type"] = "string"
            prop["description"] = (p.description or "Uploaded image ID or filename") + " (image reference)"
        elif p.type == ParamType.ENUM:
            prop["type"] = "string"
            if p.enum_values:
                prop["enum"] = p.enum_values
        else:
            prop["type"] = "string"

        if p.default is not None:
            prop["default"] = p.default
        properties[p.key] = prop
        if p.required:
            required.append(p.key)

    return {
        "type": "function",
        "function": {
            "name": f"run_workflow_{workflow_id}",
            "description": description or f"Run ComfyUI workflow: {name}",
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }
