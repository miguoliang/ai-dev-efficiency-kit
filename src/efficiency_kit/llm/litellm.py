"""LiteLLM proxy adapter — OpenAI-compatible surface, distinct provider tag."""

from __future__ import annotations

from efficiency_kit.llm.openai_compat import OpenAICompatClient


class LiteLLMClient(OpenAICompatClient):
    provider = "litellm"
