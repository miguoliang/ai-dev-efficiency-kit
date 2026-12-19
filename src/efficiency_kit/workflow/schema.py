"""Workflow YAML schema."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field


class InputSpec(BaseModel):
    schema_fields: dict[str, str] = Field(default_factory=dict, alias="schema")

    model_config = {"populate_by_name": True}


class StepSpec(BaseModel):
    id: str
    type: Literal["input", "transform", "ai_decision", "branch", "action"]
    assign: dict[str, Any] = Field(default_factory=dict)
    prompt: str | None = None
    system: str | None = None
    output_schema: dict[str, Any] = Field(default_factory=dict)
    min_confidence: float | None = None
    fallback_step: str | None = None
    source: str | None = None
    cases: dict[str, str] = Field(default_factory=dict)
    action: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    next: str | None = None


class WorkflowSpec(BaseModel):
    name: str
    version: int = 1
    description: str = ""
    confidence_threshold: float = 0.7
    input: InputSpec = Field(default_factory=InputSpec)
    steps: list[StepSpec]


def load_workflow(path: Path) -> WorkflowSpec:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return WorkflowSpec.model_validate(raw)
