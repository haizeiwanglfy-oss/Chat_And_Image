"""Async image generation task queue — runs independently from chat."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Awaitable

from app.config import settings
from app.models.schemas import ImageTask, ImageTaskStatus, ParamType, WorkflowConfig
from app.services.backend_utils import is_runninghub_backend
from app.services.comfyui_client import ComfyUIClient, ComfyUIError
from app.services.runninghub_client import RunningHubClient, RunningHubError
from app.services.workflow_engine import apply_params, _set_nested
from app.services.duck_decode import decode_duck_file, extract_duck_password_from_workflow
from app.storage.file_store import backend_store, workflow_store
from app.storage.user_settings import user_settings_store


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


TaskListener = Callable[[ImageTask], Awaitable[None]]


class ImageTaskQueue:
    def __init__(self) -> None:
        self._tasks: dict[str, ImageTask] = {}
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._listeners: list[TaskListener] = []
        self._running = False

    def add_listener(self, listener: TaskListener) -> None:
        self._listeners.append(listener)

    async def _notify(self, task: ImageTask) -> None:
        for listener in self._listeners:
            try:
                await listener(task)
            except Exception:
                pass

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._worker_task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    def list_tasks(self) -> list[ImageTask]:
        return sorted(self._tasks.values(), key=lambda t: t.created_at, reverse=True)

    def get_task(self, task_id: str) -> ImageTask | None:
        return self._tasks.get(task_id)

    async def submit(
        self,
        workflow_id: str,
        params: dict[str, Any],
        backend_id: str | None = None,
        source: str = "manual",
        locked_defaults: dict[str, Any] | None = None,
    ) -> ImageTask:
        wf = workflow_store.get(workflow_id)
        if not wf:
            raise ValueError(f"Workflow '{workflow_id}' not found")

        backend_id = backend_id or settings.default_comfyui_backend_id
        task = ImageTask(
            id=str(uuid.uuid4())[:12],
            workflow_id=workflow_id,
            backend_id=backend_id,
            status=ImageTaskStatus.QUEUED,
            params=params,
            locked_defaults=locked_defaults or {},
            created_at=_now(),
            source=source,  # type: ignore[arg-type]
        )
        self._tasks[task.id] = task
        await self._queue.put(task.id)
        await self._notify(task)
        return task

    async def _worker(self) -> None:
        while self._running:
            try:
                task_id = await asyncio.wait_for(self._queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            task = self._tasks.get(task_id)
            if task:
                await self._execute(task)

    async def _execute(self, task: ImageTask) -> None:
        task.status = ImageTaskStatus.RUNNING
        await self._notify(task)

        wf = workflow_store.get(task.workflow_id)
        if not wf:
            task.status = ImageTaskStatus.FAILED
            task.error = "Workflow not found"
            task.completed_at = _now()
            await self._notify(task)
            return

        backend = backend_store.get(task.backend_id)
        if not backend:
            task.status = ImageTaskStatus.FAILED
            task.error = "Backend not found"
            task.completed_at = _now()
            await self._notify(task)
            return

        try:
            if is_runninghub_backend(backend):
                await self._execute_runninghub(task, wf, backend)
            else:
                await self._execute_comfyui(task, wf, backend)

        except (ComfyUIError, RunningHubError, ValueError) as e:
            task.status = ImageTaskStatus.FAILED
            task.error = str(e)
        except Exception as e:
            task.status = ImageTaskStatus.FAILED
            task.error = f"Unexpected error: {e}"

        task.completed_at = _now()
        await self._notify(task)

    async def _execute_comfyui(self, task: ImageTask, wf: WorkflowConfig, backend) -> None:
        locked = task.locked_defaults or wf.locked_defaults
        workflow_json = apply_params(
            wf.base_workflow,
            wf.llm_editable_params,
            task.params,
            locked_defaults=locked,
        )
        await self._resolve_image_params(workflow_json, wf, task.params, task.backend_id)

        client = ComfyUIClient(backend)
        try:
            prompt_id = await client.queue_prompt(workflow_json)
            task.prompt_id = prompt_id
            await self._notify(task)

            history = await client.wait_for_completion(prompt_id)
            images = ComfyUIClient.extract_output_images(history)
            await self._save_output_images(task, client, images)
            self._auto_decode_outputs(task, wf)
            task.status = ImageTaskStatus.COMPLETED
        finally:
            await client.close()

    async def _execute_runninghub(self, task: ImageTask, wf: WorkflowConfig, backend) -> None:
        node_list = await self._build_runninghub_node_list(wf, task.params, backend)
        if not node_list:
            raise RunningHubError("没有可提交的 workflow 参数")

        client = RunningHubClient(backend)
        try:
            rh_task_id = await client.submit_workflow(node_list)
            task.prompt_id = rh_task_id
            await self._notify(task)

            results = await client.wait_for_outputs(rh_task_id)
            out_dir = settings.uploads_dir / "outputs" / task.id
            out_dir.mkdir(parents=True, exist_ok=True)
            saved: list[str] = []

            for i, item in enumerate(results):
                if not isinstance(item, dict):
                    continue
                file_url = item.get("fileUrl") or item.get("url")
                if not file_url:
                    continue
                data = await client.download_url(file_url)
                ext = Path(file_url.split("?")[0]).suffix or ".png"
                out_path = out_dir / f"{i}_output{ext}"
                out_path.write_bytes(data)
                saved.append(str(out_path.relative_to(settings.data_dir)))

            if not saved:
                raise RunningHubError(f"任务完成但未返回图片: {json.dumps(results, ensure_ascii=False)[:300]}")

            task.output_images = saved
            self._auto_decode_outputs(task, wf)
            task.status = ImageTaskStatus.COMPLETED
        finally:
            await client.close()

    async def _save_output_images(
        self,
        task: ImageTask,
        client: ComfyUIClient,
        images: list[dict[str, str]],
    ) -> None:
        saved: list[str] = []
        out_dir = settings.uploads_dir / "outputs" / task.id
        out_dir.mkdir(parents=True, exist_ok=True)

        for i, img in enumerate(images):
            data = await client.get_image_bytes(
                img["filename"],
                img.get("subfolder", ""),
                img.get("type", "output"),
            )
            out_path = out_dir / f"{i}_{img['filename']}"
            out_path.write_bytes(data)
            saved.append(str(out_path.relative_to(settings.data_dir)))

        task.output_images = saved

    def _auto_decode_outputs(self, task: ImageTask, wf: WorkflowConfig) -> None:
        if not user_settings_store.get_auto_duck_decode():
            return
        password = extract_duck_password_from_workflow(wf.base_workflow)
        for raw_path in task.output_images:
            if raw_path in task.decoded_images:
                continue
            result = decode_duck_file(raw_path, password)
            if result.success and result.relative_path:
                task.decoded_images[raw_path] = result.relative_path

    async def _build_runninghub_node_list(
        self,
        wf: WorkflowConfig,
        params: dict[str, Any],
        backend,
    ) -> list[dict[str, str]]:
        client = RunningHubClient(backend)
        node_list: list[dict[str, str]] = []
        try:
            for p in wf.llm_editable_params:
                value = params.get(p.key)
                if value is None:
                    continue
                field_name = p.field.split(".")[-1]
                if p.type == ParamType.IMAGE:
                    local_path = self._resolve_local_image_path(str(value))
                    if not local_path:
                        raise RunningHubError(
                            f"参考图不存在: {value}。请先在聊天中上传图片，或检查路径。"
                        )
                    value = await client.upload_file(local_path)
                node_list.append(
                    {
                        "nodeId": p.node_id,
                        "fieldName": field_name,
                        "fieldValue": str(value),
                    }
                )
        finally:
            await client.close()
        return node_list

    @staticmethod
    def _resolve_local_image_path(image_ref: str) -> Path | None:
        for candidate in (
            settings.data_dir / image_ref,
            settings.uploads_dir / Path(image_ref).name,
            settings.uploads_dir / image_ref,
        ):
            if candidate.exists():
                return candidate
        return None

    async def _resolve_image_params(
        self,
        workflow_json: dict,
        wf: WorkflowConfig,
        params: dict[str, Any],
        backend_id: str,
    ) -> None:
        """Replace image IDs with ComfyUI-uploaded filenames."""
        backend = backend_store.get(backend_id)
        if not backend:
            return

        for p in wf.llm_editable_params:
            if p.type.value != "image":
                continue
            image_ref = params.get(p.key)
            if not image_ref:
                continue
            local_path = self._resolve_local_image_path(str(image_ref))
            if not local_path:
                raise ComfyUIError(
                    f"参考图不存在: {image_ref}。请先在聊天中上传图片。"
                )
            client = ComfyUIClient(backend)
            try:
                uploaded = await client.upload_image(local_path)
                node = workflow_json.get(p.node_id, {})
                _set_nested(node, p.field, uploaded)
            finally:
                await client.close()


task_queue = ImageTaskQueue()
