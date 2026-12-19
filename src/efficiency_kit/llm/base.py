"""LLM client protocol and token-cost helpers."""

from __future__ import annotations

from typing import Any, Protocol

# Sample unit prices used only for offline ROI math. Not vendor quotes.
SAMPLE_PRICE_PER_1K = {
    "mock": (0.0, 0.0),
    "gpt-4o-mini": (0.00015, 0.0006),
    "claude-3-5-sonnet-latest": (0.003, 0.015),
}


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prompt_rate, completion_rate = SAMPLE_PRICE_PER_1K.get(model, (0.0002, 0.0008))
    return (prompt_tokens / 1000.0) * prompt_rate + (completion_tokens / 1000.0) * completion_rate


def count_tokens(text: str) -> int:
    """Cheap deterministic token estimate (~4 chars / token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


class LLMClient(Protocol):
    provider: str
    model: str

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        json_schema: dict[str, Any] | None = None,
        workflow: str | None = None,
    ) -> Any: ...


def system_join(prompt: str, system: str | None) -> str:
    if system:
        return f"{system}\n\n{prompt}"
    return prompt
