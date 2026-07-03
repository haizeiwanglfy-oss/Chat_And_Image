"""LLM provider router using LiteLLM for multi-vendor support."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

from app.models.schemas import LLMProviderConfig

_litellm = None


def _get_litellm():
    global _litellm
    if _litellm is None:
        import tiktoken_ext.openai_public  # noqa: F401 — PyInstaller frozen builds

        import litellm

        litellm.suppress_debug_info = True
        _litellm = litellm
    return _litellm


def _resolve_model(config: LLMProviderConfig) -> str:
    provider = config.provider.lower()
    model = config.model
    if provider == "openai_compatible":
        if "/" not in model:
            return f"openai/{model}"
        return model
    if provider in ("openai", "anthropic", "deepseek", "gemini", "google"):
        if "/" not in model:
            return f"{provider}/{model}" if provider != "google" else f"gemini/{model}"
    return model


class LLMRouter:
    async def chat(
        self,
        config: LLMProviderConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        stream: bool = False,
    ) -> Any:
        litellm = _get_litellm()
        kwargs: dict[str, Any] = {
            "model": _resolve_model(config),
            "messages": messages,
            "temperature": config.temperature,
            "stream": stream,
        }
        if config.api_key:
            kwargs["api_key"] = config.api_key
        if config.base_url:
            kwargs["api_base"] = config.base_url
        if config.max_tokens:
            kwargs["max_tokens"] = config.max_tokens
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        return await litellm.acompletion(**kwargs)

    async def stream_text(
        self,
        config: LLMProviderConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[str]:
        response = await self.chat(config, messages, tools=tools, stream=True)
        async for chunk in response:
            delta = chunk.choices[0].delta
            if delta.content:
                yield delta.content

    async def chat_with_tools(
        self,
        config: LLMProviderConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        response = await self.chat(config, messages, tools=tools, stream=False)
        choice = response.choices[0]
        message = choice.message

        result: dict[str, Any] = {
            "content": message.content or "",
            "tool_calls": [],
        }

        if message.tool_calls:
            for tc in message.tool_calls:
                result["tool_calls"].append(
                    {
                        "id": tc.id,
                        "name": tc.function.name,
                        "arguments": json.loads(tc.function.arguments),
                    }
                )
        return result


llm_router = LLMRouter()
