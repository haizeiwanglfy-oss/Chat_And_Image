"""Helpers for ComfyUI vs RunningHub backend detection."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from app.models.schemas import ComfyUIBackend


def is_runninghub_backend(backend: ComfyUIBackend) -> bool:
    return "runninghub" in backend.base_url.lower()


def parse_runninghub_config(base_url: str) -> tuple[str, str | None]:
    """Return (host_root, workflow_id) from a RunningHub URL."""
    parsed = urlparse(base_url.strip())
    host = f"{parsed.scheme}://{parsed.netloc}"
    match = re.search(r"workflow[/](\d+)", base_url)
    workflow_id = match.group(1) if match else None
    return host, workflow_id
