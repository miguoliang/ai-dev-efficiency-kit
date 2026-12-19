"""In-process token/cost ledger plus optional Langfuse hook."""

from __future__ import annotations

from efficiency_kit.models import TokenUsage
from efficiency_kit.telemetry.langfuse import emit_generation

_USAGE: list[TokenUsage] = []
_COUNTERS: dict[str, int] = {
    "reviews_run": 0,
    "blockers_caught": 0,
    "workflows_run": 0,
    "kb_queries": 0,
    "triage_runs": 0,
}


def record_usage(usage: TokenUsage) -> None:
    _USAGE.append(usage)
    emit_generation(usage)


def bump(name: str, amount: int = 1) -> None:
    _COUNTERS[name] = _COUNTERS.get(name, 0) + amount


def usage_snapshot() -> list[TokenUsage]:
    return list(_USAGE)


def counters() -> dict[str, int]:
    return dict(_COUNTERS)


def reset_usage() -> None:
    _USAGE.clear()
    for key in list(_COUNTERS):
        _COUNTERS[key] = 0
