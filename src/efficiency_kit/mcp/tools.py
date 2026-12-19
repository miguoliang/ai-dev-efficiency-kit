"""MCP tool handlers wrapping the five efficiency pillars."""

from __future__ import annotations

from typing import Any

from efficiency_kit.aiops import triage_logs
from efficiency_kit.config import Settings
from efficiency_kit.kb import KnowledgeBase
from efficiency_kit.paths import samples_dir
from efficiency_kit.review import review_patch
from efficiency_kit.telemetry.roi import generate_roi_report

TOOL_DEFINITIONS = [
    {
        "name": "kb.search",
        "description": "Hybrid BM25 + hashing-vector search over the engineering knowledge base.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "review.diff",
        "description": "Run static + LLM review on a unified git diff patch.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patch": {"type": "string"},
                "title": {"type": "string"},
            },
            "required": ["patch"],
        },
    },
    {
        "name": "aiops.triage",
        "description": "Cluster error bursts from production logs and map them to runbooks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "logs": {"type": "string"},
                "min_burst": {"type": "integer", "default": 3},
            },
            "required": ["logs"],
        },
    },
    {
        "name": "metrics.roi_summary",
        "description": "Return the sample-labeled engineering / token ROI report.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class ToolContext:
    def __init__(self, settings: Settings, kb: KnowledgeBase | None = None) -> None:
        self.settings = settings
        self.kb = kb

    def ensure_kb(self) -> KnowledgeBase:
        if self.kb is None:
            self.kb = KnowledgeBase(settings=self.settings)
            sample = samples_dir() / "kb"
            if sample.is_dir():
                self.kb.index_path(sample)
        return self.kb


def call_tool(name: str, arguments: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if name == "kb.search":
        kb = ctx.ensure_kb()
        hits = kb.search(str(arguments["query"]), limit=int(arguments.get("limit") or 5))
        return {"hits": [hit.model_dump() for hit in hits]}
    if name == "review.diff":
        report = review_patch(
            str(arguments["patch"]),
            title=str(arguments.get("title") or "MCP review"),
            settings=ctx.settings,
        )
        return report.model_dump()
    if name == "aiops.triage":
        clusters = triage_logs(
            str(arguments["logs"]),
            min_burst=int(arguments.get("min_burst") or 3),
        )
        return {"clusters": [item.model_dump() for item in clusters]}
    if name == "metrics.roi_summary":
        report = generate_roi_report()
        return report.model_dump(mode="json")
    raise KeyError(name)
