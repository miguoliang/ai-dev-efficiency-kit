"""OpenAI-compatible Chat Completions adapter (optional, requires API key)."""

from __future__ import annotations

import json
from typing import Any

import httpx

from efficiency_kit.llm.base import count_tokens, estimate_cost_usd, system_join
from efficiency_kit.models import LLMResult, TokenUsage


class OpenAICompatClient:
    provider = "openai"

    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required when EFFICIENCY_KIT_LLM_PROVIDER=openai")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        json_schema: dict[str, Any] | None = None,
        workflow: str | None = None,
    ) -> LLMResult:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        body: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": 0}
        if json_schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "efficiency_kit", "schema": json_schema},
            }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
        content = data["choices"][0]["message"]["content"]
        parsed = _try_json(content)
        usage_raw = data.get("usage") or {}
        prompt_tokens = int(
            usage_raw.get("prompt_tokens") or count_tokens(system_join(prompt, system))
        )
        completion_tokens = int(usage_raw.get("completion_tokens") or count_tokens(content))
        return LLMResult(
            content=content,
            parsed=parsed,
            usage=TokenUsage(
                provider=self.provider,
                model=self.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                workflow=workflow,
                cost_usd=estimate_cost_usd(self.model, prompt_tokens, completion_tokens),
            ),
            raw=data,
        )


def _try_json(content: str) -> dict[str, Any] | None:
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None
