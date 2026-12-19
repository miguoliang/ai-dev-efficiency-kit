"""Shared dataclasses and Pydantic models used across pillars."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field


class Severity(StrEnum):
    BLOCKER = "blocker"
    WARNING = "warning"
    INFO = "info"


class Finding(BaseModel):
    rule_id: str
    severity: Severity
    message: str
    file: str | None = None
    line: int | None = None
    source: Literal["static", "llm"] = "static"
    evidence: str | None = None


class ReviewReport(BaseModel):
    title: str
    summary: str
    findings: list[Finding] = Field(default_factory=list)
    files_changed: int = 0
    lines_added: int = 0
    lines_removed: int = 0
    tests_touched: bool = False
    provider: str = "mock"
    passed: bool = True
    fail_on: str = "blocker"

    @computed_field
    @property
    def blocker_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == Severity.BLOCKER)

    @computed_field
    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == Severity.WARNING)


class Citation(BaseModel):
    path: str
    start_line: int
    end_line: int
    score: float
    snippet: str
    kind: str = "text"

    def ref(self) -> str:
        return f"{self.path}:{self.start_line}"


class SearchHit(BaseModel):
    chunk_id: str
    citation: Citation
    bm25: float = 0.0
    vector: float = 0.0
    rrf: float = 0.0


class TokenUsage(BaseModel):
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    workflow: str | None = None
    cost_usd: float = 0.0

    @computed_field
    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMResult(BaseModel):
    content: str
    parsed: dict[str, Any] | None = None
    usage: TokenUsage
    raw: dict[str, Any] = Field(default_factory=dict)


class WorkflowRun(BaseModel):
    name: str
    status: Literal["completed", "needs_human", "failed"]
    inputs: dict[str, Any]
    steps: list[dict[str, Any]] = Field(default_factory=list)
    output: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None


class AnomalyCluster(BaseModel):
    signature: str
    service: str
    count: int
    first_seen: str
    last_seen: str
    sample_lines: list[str]
    severity: Severity
    runbook: str
    actions: list[str]


class ROIReport(BaseModel):
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    dataset_label: str = "sample synthetic dataset — not a third-party benchmark"
    ci_lead_time_minutes: float
    ai_review_catch_rate: float
    token_spend_usd: float
    estimated_hours_saved: float
    reviews_run: int
    blockers_caught: int
    workflows_run: int
    notes: list[str] = Field(default_factory=list)
    usage: list[TokenUsage] = Field(default_factory=list)
