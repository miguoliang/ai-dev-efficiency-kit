"""Pluggable LLM clients. Default is a deterministic offline mock."""

from __future__ import annotations

from efficiency_kit.config import Settings, get_settings
from efficiency_kit.llm.anthropic import AnthropicClient
from efficiency_kit.llm.base import LLMClient
from efficiency_kit.llm.litellm import LiteLLMClient
from efficiency_kit.llm.mock import MockLLMClient
from efficiency_kit.llm.openai_compat import OpenAICompatClient


def get_llm(settings: Settings | None = None) -> LLMClient:
    cfg = settings or get_settings()
    if cfg.llm_provider == "openai":
        return OpenAICompatClient(
            api_key=cfg.openai_api_key,
            base_url=cfg.openai_base_url,
            model=cfg.openai_model,
        )
    if cfg.llm_provider == "litellm":
        return LiteLLMClient(
            api_key=cfg.litellm_api_key or cfg.openai_api_key,
            base_url=cfg.litellm_api_base or "http://127.0.0.1:4000",
            model=cfg.litellm_model,
        )
    if cfg.llm_provider == "anthropic":
        return AnthropicClient(api_key=cfg.anthropic_api_key, model=cfg.anthropic_model)
    return MockLLMClient()


__all__ = [
    "AnthropicClient",
    "LLMClient",
    "LiteLLMClient",
    "MockLLMClient",
    "OpenAICompatClient",
    "get_llm",
]
