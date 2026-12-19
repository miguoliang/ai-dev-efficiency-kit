"""Role-based allowlists for MCP tools."""

from __future__ import annotations

ROLE_ALLOWLIST: dict[str, set[str]] = {
    "admin": {"kb.search", "review.diff", "aiops.triage", "metrics.roi_summary"},
    "reviewer": {"kb.search", "review.diff"},
    "sre": {"kb.search", "aiops.triage"},
    "analyst": {"kb.search", "metrics.roi_summary"},
}

ALL_TOOLS = sorted(ROLE_ALLOWLIST["admin"])


def allowed_tools(role: str) -> set[str]:
    return set(ROLE_ALLOWLIST.get(role, set()))


def is_allowed(role: str, tool: str) -> bool:
    return tool in allowed_tools(role)
