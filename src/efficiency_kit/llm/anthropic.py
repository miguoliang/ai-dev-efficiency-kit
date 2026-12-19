"""Anthropic Messages API adapter (optional)."""

from __future__ import annotations

import json
from typing import Any

import httpx

from efficiency_kit.llm.base import count_tokens, estimate_cost_usd, system_join
from efficiency_kit.models import LLMResult, TokenUsage


class AnthropicClient:
    provider = "anthropic"

    def __init__(self, api_key: str | None, model: str, timeout: float = 30.0) -> None:
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required when EFFICIENCY_KIT_LLM_PROVIDER=anthropic"
            )
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.base_url = "https://api.anthropic.com/v1"

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        json_schema: dict[str, Any] | None = None,
        workflow: str | None = None,
    ) -> LLMResult:
        user_prompt = prompt
        if json_schema:
            user_prompt += "\n\nRespond with JSON matching this schema:\n" + json.dumps(json_schema)
        body: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        if system:
            body["system"] = system
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(f"{self.base_url}/messages", json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
        parts = data.get("content") or []
        content = "".join(part.get("text", "") for part in parts if part.get("type") == "text")
        parsed = _try_json(content)
        usage_raw = data.get("usage") or {}
        prompt_tokens = int(
            usage_raw.get("input_tokens") or count_tokens(system_join(prompt, system))
        )
        completion_tokens = int(usage_raw.get("output_tokens") or count_tokens(content))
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
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            try:
                value = json.loads(content[start : end + 1])
            except json.JSONDecodeError:
                return None
        else:
            return None
    return value if isinstance(value, dict) else None
