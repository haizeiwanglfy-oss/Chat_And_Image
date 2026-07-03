"""RunningHub cloud workflow API (V2 run + file upload)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Callable, Awaitable

import httpx

from app.models.schemas import ComfyUIBackend
from app.services.backend_utils import parse_runninghub_config


class RunningHubError(Exception):
    pass


class RunningHubClient:
    def __init__(self, backend: ComfyUIBackend) -> None:
        self.backend = backend
        self.host, self.workflow_id = parse_runninghub_config(backend.base_url)
        if not self.api_key:
            raise RunningHubError("RunningHub 后端需要填写 API Key")
        if not self.workflow_id:
            raise RunningHubError(
                "RunningHub URL 需包含 workflow ID，例如："
                "https://www.runninghub.ai/openapi/v2/run/workflow/1234567890"
            )
        self._client = httpx.AsyncClient(
            base_url=self.host,
            timeout=httpx.Timeout(120.0, connect=15.0),
        )

    @property
    def api_key(self) -> str | None:
        return self.backend.api_key

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    async def close(self) -> None:
        await self._client.aclose()

    async def health_check(self) -> dict[str, Any]:
        if not self.api_key:
            return {
                "ok": False,
                "url": self.backend.base_url,
                "error": "未填写 API Key",
            }
        if not self.workflow_id:
            return {
                "ok": False,
                "url": self.backend.base_url,
                "error": "URL 中未找到 workflow ID",
            }
        return {
            "ok": True,
            "url": self.backend.base_url,
            "platform": "runninghub",
            "workflow_id": self.workflow_id,
        }

    async def upload_file(self, file_path: Path, file_type: str = "input") -> str:
        with file_path.open("rb") as f:
            resp = await self._client.post(
                "/task/openapi/upload",
                data={"apiKey": self.api_key, "fileType": file_type},
                files={"file": (file_path.name, f, "application/octet-stream")},
            )
        if resp.status_code >= 400:
            raise RunningHubError(f"Upload failed (HTTP {resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        if data.get("code") != 0:
            raise RunningHubError(f"Upload failed: {data.get('msg', data)}")
        file_name = (data.get("data") or {}).get("fileName")
        if not file_name:
            raise RunningHubError(f"Upload failed: unexpected response {data}")
        return file_name

    async def submit_workflow(self, node_info_list: list[dict[str, str]]) -> str:
        resp = await self._client.post(
            f"/openapi/v2/run/workflow/{self.workflow_id}",
            headers={**self._auth_headers(), "Content-Type": "application/json"},
            json={"nodeInfoList": node_info_list},
        )
        if resp.status_code >= 400:
            raise RunningHubError(f"Submit failed (HTTP {resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        if data.get("code") not in (0, None) and data.get("status") not in ("SUCCESS", "RUNNING", "QUEUED"):
            # V2 may return taskId at top level or in data
            if data.get("code") not in (0, 200):
                msg = data.get("msg") or data.get("errorMessage") or data
                raise RunningHubError(f"Submit failed: {msg}")
        task_id = (
            data.get("taskId")
            or data.get("data", {}).get("taskId")
            or data.get("data", {}).get("task_id")
        )
        if not task_id:
            raise RunningHubError(f"No taskId in response: {data}")
        return str(task_id)

    async def query_task(self, task_id: str) -> dict[str, Any]:
        resp = await self._client.post(
            "/openapi/v2/query",
            headers={**self._auth_headers(), "Content-Type": "application/json"},
            json={"taskId": task_id},
        )
        if resp.status_code >= 400:
            raise RunningHubError(f"Query failed (HTTP {resp.status_code}): {resp.text[:500]}")
        return resp.json()

    async def wait_for_outputs(
        self,
        task_id: str,
        poll_interval: float = 5.0,
        timeout: float = 600.0,
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> list[dict[str, Any]]:
        elapsed = 0.0
        while elapsed < timeout:
            result = await self.query_task(task_id)
            code = result.get("code")
            data = result.get("data") or result

            status = str(data.get("status", "")).upper()
            if code == 0 and data.get("results"):
                if on_progress:
                    await on_progress("completed")
                results = data.get("results")
                return results if isinstance(results, list) else [results]
            if status in ("SUCCESS", "SUCCEED", "COMPLETED") and data.get("results"):
                if on_progress:
                    await on_progress("completed")
                results = data.get("results")
                return results if isinstance(results, list) else [results]

            if code == 805 or status in ("FAILED", "ERROR"):
                reason = data.get("failedReason") or data.get("errorMessage") or result.get("msg")
                raise RunningHubError(f"RunningHub task failed: {reason}")

            if code in (804, 813) or status in ("RUNNING", "QUEUED", "PENDING", ""):
                if on_progress:
                    await on_progress("running")
            else:
                # Legacy polling via outputs endpoint
                legacy = await self._query_outputs_legacy(task_id)
                if legacy is not None:
                    return legacy

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        raise RunningHubError(f"Timeout waiting for RunningHub task {task_id}")

    async def _query_outputs_legacy(self, task_id: str) -> list[dict[str, Any]] | None:
        resp = await self._client.post(
            "/task/openapi/outputs",
            headers={"Content-Type": "application/json"},
            json={"apiKey": self.api_key, "taskId": task_id},
        )
        if resp.status_code >= 400:
            return None
        result = resp.json()
        code = result.get("code")
        data = result.get("data")
        if code == 0 and data:
            return data if isinstance(data, list) else [data]
        if code == 805:
            reason = (data or {}).get("failedReason") if isinstance(data, dict) else data
            raise RunningHubError(f"RunningHub task failed: {reason}")
        return None

    async def download_url(self, url: str) -> bytes:
        resp = await self._client.get(url)
        if resp.status_code >= 400:
            raise RunningHubError(f"Download failed (HTTP {resp.status_code}): {url}")
        return resp.content
