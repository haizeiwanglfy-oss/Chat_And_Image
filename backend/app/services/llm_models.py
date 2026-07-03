"""Fetch available models from LLM provider APIs."""

from __future__ import annotations

from typing import Any

import httpx

from app.models.schemas import LLMProviderConfig

DEFAULT_BASE_URLS: dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "deepseek": "https://api.deepseek.com/v1",
}


class LLMModelsError(Exception):
    pass


def _normalize_base_url(base_url: str) -> str:
    return base_url.rstrip("/")


def _resolve_base_url(provider: str, base_url: str | None) -> str:
    if provider == "openai_compatible":
        if not base_url or not base_url.strip():
            raise LLMModelsError("OpenAI 兼容接口需要填写 Base URL")
        return _normalize_base_url(base_url)
    if base_url and base_url.strip():
        return _normalize_base_url(base_url)
    default = DEFAULT_BASE_URLS.get(provider)
    if not default:
        raise LLMModelsError(f"Provider '{provider}' 不支持自动拉取模型")
    return default


def _parse_openai_models(data: dict[str, Any]) -> list[str]:
    items = data.get("data", [])
    models: list[str] = []
    for item in items:
        if isinstance(item, dict):
            mid = item.get("id")
            if mid:
                models.append(str(mid))
    return sorted(set(models))


def _parse_anthropic_models(data: dict[str, Any]) -> list[str]:
    items = data.get("data", [])
    models: list[str] = []
    for item in items:
        if isinstance(item, dict):
            mid = item.get("id")
            if mid:
                models.append(str(mid))
    return sorted(set(models))


def _parse_gemini_models(data: dict[str, Any]) -> list[str]:
    items = data.get("models", [])
    models: list[str] = []
    for item in items:
        if isinstance(item, dict):
            name = item.get("name", "")
            if name.startswith("models/"):
                name = name[7:]
            supported = item.get("supportedGenerationMethods", [])
            if name and (not supported or "generateContent" in supported):
                models.append(name)
    return sorted(set(models))


async def fetch_models(
    provider: str,
    api_key: str | None = None,
    base_url: str | None = None,
) -> list[str]:
    provider = provider.lower()
    if not api_key or not api_key.strip():
        raise LLMModelsError("请先填写 API Key")

    api_key = api_key.strip()
    timeout = httpx.Timeout(30.0, connect=10.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        if provider == "gemini":
            url = "https://generativelanguage.googleapis.com/v1beta/models"
            resp = await client.get(url, params={"key": api_key})
            if resp.status_code >= 400:
                raise LLMModelsError(f"拉取失败 ({resp.status_code}): {resp.text[:300]}")
            return _parse_gemini_models(resp.json())

        if provider == "anthropic":
            url_base = _resolve_base_url(provider, base_url)
            resp = await client.get(
                f"{url_base}/models",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
            )
            if resp.status_code >= 400:
                raise LLMModelsError(f"拉取失败 ({resp.status_code}): {resp.text[:300]}")
            return _parse_anthropic_models(resp.json())

        # OpenAI-compatible format (openai, deepseek, openai_compatible, etc.)
        url_base = _resolve_base_url(provider, base_url)
        resp = await client.get(
            f"{url_base}/models",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        if resp.status_code >= 400:
            raise LLMModelsError(f"拉取失败 ({resp.status_code}): {resp.text[:300]}")
        models = _parse_openai_models(resp.json())
        if not models:
            raise LLMModelsError("未获取到任何模型，请检查 API Key 与 Base URL")
        return models


async def fetch_models_from_config(config: LLMProviderConfig) -> list[str]:
    return await fetch_models(config.provider, config.api_key, config.base_url)
