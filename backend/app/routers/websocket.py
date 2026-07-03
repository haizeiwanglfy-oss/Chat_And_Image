"""WebSocket endpoints for streaming chat and task updates."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models.schemas import ChatMessage
from app.services.agent_service import agent_service
from app.services.llm_router import llm_router
from app.services.task_queue import task_queue
from app.storage.file_store import preset_store

ws_router = APIRouter()


@ws_router.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            action = data.get("action", "chat")

            if action == "chat":
                messages = [ChatMessage.model_validate(m) for m in data.get("messages", [])]
                preset_id = data.get("preset_id")

                preset = preset_store.get(preset_id) if preset_id else None
                llm_config = agent_service.resolve_llm_config(preset)
                system_prompt = agent_service.build_system_prompt(preset)
                tools = agent_service.build_tools(preset)

                api_messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
                for msg in messages:
                    api_messages.append({"role": msg.role, "content": msg.content})

                if tools and data.get("use_tools", True):
                    result = await agent_service.run_turn(messages, preset_id)
                    await websocket.send_json({"type": "message", "data": result})
                else:
                    await websocket.send_json({"type": "stream_start"})
                    async for token in llm_router.stream_text(llm_config, api_messages):
                        await websocket.send_json({"type": "token", "data": token})
                    await websocket.send_json({"type": "stream_end"})

            elif action == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        pass


@ws_router.websocket("/ws/tasks")
async def ws_tasks(websocket: WebSocket):
    await websocket.accept()

    async def on_update(task):
        try:
            await websocket.send_json({"type": "task_update", "data": task.model_dump()})
        except Exception:
            pass

    task_queue.add_listener(on_update)

    try:
        await websocket.send_json(
            {"type": "tasks_snapshot", "data": [t.model_dump() for t in task_queue.list_tasks()]}
        )
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            if data.get("action") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
