"""Optional Langfuse HTTP hook. No-ops when keys are absent."""

from __future__ import annotations

from efficiency_kit.config import get_settings
from efficiency_kit.models import TokenUsage


def emit_generation(usage: TokenUsage) -> None:
    settings = get_settings()
    if not (
        settings.langfuse_host and settings.langfuse_public_key and settings.langfuse_secret_key
    ):
        return
    try:
        import httpx
    except ImportError:
        return
    payload = {
        "batch": [
            {
                "type": "generation-create",
                "body": {
                    "name": usage.workflow or "llm.complete",
                    "model": usage.model,
                    "usage": {
                        "promptTokens": usage.prompt_tokens,
                        "completionTokens": usage.completion_tokens,
                        "totalTokens": usage.total_tokens,
                    },
                    "metadata": {"provider": usage.provider, "cost_usd": usage.cost_usd},
                },
            }
        ]
    }
    try:
        httpx.post(
            f"{settings.langfuse_host.rstrip('/')}/api/public/ingestion",
            json=payload,
            auth=(settings.langfuse_public_key, settings.langfuse_secret_key),
            timeout=2.0,
        )
    except Exception:
        return
