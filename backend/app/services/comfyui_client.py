"""ComfyUI HTTP/WebSocket client adapter for local and cloud backends."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Callable, Awaitable

import httpx

from app.models.schemas import ComfyUIBackend


class ComfyUIError(Exception):
    pass


class ComfyUIClient:
    def __init__(self, backend: ComfyUIBackend) -> None:
        self.backend = backend
        headers = dict(backend.headers)
        if backend.api_key:
            headers.setdefault("Authorization", f"Bearer {backend.api_key}")
        self._client = httpx.AsyncClient(
            base_url=backend.base_url.rstrip("/"),
            headers=headers,
            timeout=httpx.Timeout(120.0, connect=10.0),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def upload_image(self, file_path: Path, subfolder: str = "", overwrite: bool = True) -> str:
        with file_path.open("rb") as f:
            files = {"image": (file_path.name, f, "application/octet-stream")}
            data = {"subfolder": subfolder, "overwrite": str(overwrite).lower()}
            resp = await self._client.post("/upload/image", files=files, data=data)
        if resp.status_code >= 400:
            detail = resp.text.strip() or f"HTTP {resp.status_code}"
            raise ComfyUIError(f"Upload failed: {detail}")
        result = resp.json()
        name = result.get("name", file_path.name)
        sub = result.get("subfolder", "")
        if sub:
            return f"{sub}/{name}"
        return name

    async def queue_prompt(self, workflow: dict[str, Any], client_id: str | None = None) -> str:
        client_id = client_id or str(uuid.uuid4())
        payload = {"prompt": workflow, "client_id": client_id}
        resp = await self._client.post("/prompt", json=payload)
        if resp.status_code >= 400:
            raise ComfyUIError(f"Queue prompt failed: {resp.text}")
        data = resp.json()
        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise ComfyUIError(f"No prompt_id in response: {data}")
        return prompt_id

    async def get_history(self, prompt_id: str) -> dict[str, Any]:
        resp = await self._client.get(f"/history/{prompt_id}")
        if resp.status_code >= 400:
            raise ComfyUIError(f"History fetch failed: {resp.text}")
        return resp.json()

    async def get_image_bytes(self, filename: str, subfolder: str = "", folder_type: str = "output") -> bytes:
        params = {"filename": filename, "subfolder": subfolder, "type": folder_type}
        resp = await self._client.get("/view", params=params)
        if resp.status_code >= 400:
            raise ComfyUIError(f"Image fetch failed: {resp.text}")
        return resp.content

    async def wait_for_completion(
        self,
        prompt_id: str,
        poll_interval: float = 1.0,
        timeout: float = 600.0,
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        elapsed = 0.0
        while elapsed < timeout:
            history = await self.get_history(prompt_id)
            if prompt_id in history:
                entry = history[prompt_id]
                status = entry.get("status", {})
                if status.get("completed"):
                    if on_progress:
                        await on_progress("completed")
                    return entry
                if status.get("status_str") == "error":
                    messages = status.get("messages", [])
                    raise ComfyUIError(f"ComfyUI execution error: {messages}")
            if on_progress:
                await on_progress("running")
            await asyncio.sleep(poll_interval)
            elapsed += poll_interval
        raise ComfyUIError(f"Timeout waiting for prompt {prompt_id}")

    @staticmethod
    def extract_output_images(history_entry: dict[str, Any]) -> list[dict[str, str]]:
        outputs = history_entry.get("outputs", {})
        images: list[dict[str, str]] = []
        for node_output in outputs.values():
            if not isinstance(node_output, dict):
                continue
            for img in node_output.get("images", []):
                images.append(
                    {
                        "filename": img.get("filename", ""),
                        "subfolder": img.get("subfolder", ""),
                        "type": img.get("type", "output"),
                    }
                )
        return images

    async def health_check(self) -> dict[str, Any]:
        try:
            resp = await self._client.get("/system_stats")
            if resp.status_code == 200:
                return {"ok": True, "status_code": resp.status_code, "url": self.backend.base_url}
            return {
                "ok": False,
                "status_code": resp.status_code,
                "url": self.backend.base_url,
                "error": resp.text[:300] if resp.text else f"HTTP {resp.status_code}",
            }
        except httpx.HTTPError as e:
            return {"ok": False, "status_code": None, "url": self.backend.base_url, "error": str(e)}
