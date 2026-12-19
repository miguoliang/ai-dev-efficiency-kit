"""FastAPI application exposing review, KB, workflow, AIOps, and ROI routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from efficiency_kit import __version__
from efficiency_kit.aiops import triage_logs
from efficiency_kit.config import Settings, get_settings
from efficiency_kit.kb import KnowledgeBase
from efficiency_kit.paths import samples_dir, workflows_dir
from efficiency_kit.review import render_markdown, review_patch
from efficiency_kit.telemetry.otel import setup_telemetry
from efficiency_kit.telemetry.roi import generate_roi_report, render_roi_markdown
from efficiency_kit.workflow import run_workflow


class ReviewRequest(BaseModel):
    patch: str
    title: str = "AI code review"


class KBQueryRequest(BaseModel):
    query: str
    limit: int = 5
    index_root: str | None = None


class WorkflowRunRequest(BaseModel):
    name: str
    inputs: dict[str, Any] = Field(default_factory=dict)


class TriageRequest(BaseModel):
    logs: str
    min_burst: int = 3


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    setup_telemetry(cfg)
    application = FastAPI(
        title="AI Dev Efficiency Kit",
        version=__version__,
        description="Offline-first reference service for AI-native engineering efficiency.",
    )
    state: dict[str, Any] = {"settings": cfg, "kb": None}

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__, "provider": cfg.llm_provider}

    @application.post("/v1/review")
    def review(body: ReviewRequest) -> dict[str, Any]:
        report = review_patch(body.patch, title=body.title, settings=cfg)
        return {
            "report": report.model_dump(),
            "markdown": render_markdown(report),
            "exit_code": 0 if report.passed else 1,
        }

    @application.post("/v1/kb/query")
    def kb_query(body: KBQueryRequest) -> dict[str, Any]:
        kb = _kb(state, cfg, body.index_root)
        hits = kb.search(body.query, limit=body.limit)
        return {
            "query": body.query,
            "hits": [
                {
                    **hit.model_dump(),
                    "citation_ref": hit.citation.ref(),
                }
                for hit in hits
            ],
        }

    @application.post("/v1/workflows/run")
    def workflows_run(body: WorkflowRunRequest) -> dict[str, Any]:
        path = workflows_dir() / f"{body.name}.yaml"
        if not path.is_file():
            raise HTTPException(status_code=404, detail=f"workflow not found: {body.name}")
        result = run_workflow(path, body.inputs, settings=cfg)
        return result.model_dump(mode="json")

    @application.post("/v1/aiops/triage")
    def aiops_triage(body: TriageRequest) -> dict[str, Any]:
        clusters = triage_logs(body.logs, min_burst=body.min_burst)
        return {"clusters": [item.model_dump() for item in clusters]}

    @application.get("/v1/metrics/roi")
    def metrics_roi() -> dict[str, Any]:
        report = generate_roi_report()
        return {"report": report.model_dump(mode="json"), "markdown": render_roi_markdown(report)}

    return application


def _kb(state: dict[str, Any], settings: Settings, index_root: str | None) -> KnowledgeBase:
    if state["kb"] is None:
        kb = KnowledgeBase(settings=settings)
        root = Path(index_root) if index_root else samples_dir() / "kb"
        if root.is_dir():
            kb.index_path(root)
        state["kb"] = kb
    return state["kb"]  # type: ignore[return-value]


app = create_app()
