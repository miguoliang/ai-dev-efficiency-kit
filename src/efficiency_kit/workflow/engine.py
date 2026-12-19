"""Dify / n8n-style linear+branch runner with structured AI decisions."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from efficiency_kit.config import Settings, get_settings
from efficiency_kit.llm import get_llm
from efficiency_kit.llm.base import LLMClient
from efficiency_kit.models import WorkflowRun
from efficiency_kit.telemetry.otel import start_span
from efficiency_kit.telemetry.recorder import bump, record_usage
from efficiency_kit.workflow.schema import StepSpec, WorkflowSpec, load_workflow
from efficiency_kit.workflow.steps import (
    apply_transform,
    lookup,
    render_template,
    run_action,
    validate_json,
)


class WorkflowEngine:
    def __init__(self, settings: Settings | None = None, llm: LLMClient | None = None) -> None:
        self.settings = settings or get_settings()
        self.llm = llm or get_llm(self.settings)

    def run(self, spec: WorkflowSpec, inputs: dict[str, Any]) -> WorkflowRun:
        with start_span("workflow.run", {"workflow": spec.name}):
            bump("workflows_run")
            run = WorkflowRun(name=spec.name, status="completed", inputs=inputs)
            ctx: dict[str, Any] = {"input": dict(inputs), "steps": {}}
            by_id = {step.id: step for step in spec.steps}
            current = spec.steps[0].id if spec.steps else None
            visited: set[str] = set()
            while current and current not in visited:
                visited.add(current)
                step = by_id[current]
                result, nxt = self._execute_step(spec, step, ctx)
                run.steps.append(result)
                ctx["steps"][step.id] = result.get("output") or {}
                ctx[step.id] = ctx["steps"][step.id]
                if result.get("status") == "needs_human":
                    run.status = "needs_human"
                    current = step.fallback_step or nxt
                    if step.type == "ai_decision" and step.fallback_step:
                        continue
                    break
                if result.get("status") == "error":
                    run.status = "failed"
                    break
                current = nxt
            run.output = {key: ctx["steps"].get(key) for key in ctx["steps"]}
            run.finished_at = datetime.now(UTC)
            return run

    def _execute_step(
        self,
        spec: WorkflowSpec,
        step: StepSpec,
        ctx: dict[str, Any],
    ) -> tuple[dict[str, Any], str | None]:
        if step.type in {"input", "transform"}:
            output = apply_transform(step.assign, ctx) if step.assign else dict(ctx["input"])
            return _ok(step, output), step.next or _sequential(spec, step.id)
        if step.type == "ai_decision":
            return self._ai_decision(spec, step, ctx)
        if step.type == "branch":
            source = step.source or ""
            value = str(lookup(ctx, source) if source else "")
            target = step.cases.get(value) or step.cases.get("default")
            output = {"matched": value, "target": target}
            return _ok(step, output), target
        if step.type == "action":
            output = run_action(step.action or "log", step.params, ctx)
            return _ok(step, output), step.next
        return _ok(step, {}), step.next

    def _ai_decision(
        self,
        spec: WorkflowSpec,
        step: StepSpec,
        ctx: dict[str, Any],
    ) -> tuple[dict[str, Any], str | None]:
        prompt = render_template(step.prompt or "", ctx)
        system = step.system or f"TASK:{spec.name}\nReturn JSON only."
        schema = step.output_schema or {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "confidence": {"type": "number"},
                "reason": {"type": "string"},
            },
            "required": ["action", "confidence"],
        }
        result = self.llm.complete(
            prompt,
            system=system,
            json_schema=schema,
            workflow=spec.name,
        )
        record_usage(result.usage)
        parsed = result.parsed or {}
        errors = validate_json(parsed, schema)
        threshold = step.min_confidence or spec.confidence_threshold
        confidence = float(parsed.get("confidence") or 0.0)
        status = "ok"
        if errors:
            status = "needs_human"
            parsed = {**parsed, "validation_errors": errors, "action": "human_review"}
        elif confidence < threshold:
            status = "needs_human"
            parsed = {**parsed, "fallback": True, "action": parsed.get("action") or "human_review"}
        nxt = (
            step.fallback_step
            if status == "needs_human"
            else (step.next or _sequential(spec, step.id))
        )
        payload = {
            "id": step.id,
            "type": step.type,
            "status": status,
            "output": parsed,
            "confidence": confidence,
            "usage": result.usage.model_dump(),
        }
        return payload, nxt


def run_workflow(
    path: Path,
    inputs: dict[str, Any],
    *,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
) -> WorkflowRun:
    spec = load_workflow(path)
    return WorkflowEngine(settings=settings, llm=llm).run(spec, inputs)


def _ok(step: StepSpec, output: dict[str, Any]) -> dict[str, Any]:
    return {"id": step.id, "type": step.type, "status": "ok", "output": output}


def _sequential(spec: WorkflowSpec, step_id: str) -> str | None:
    ids = [step.id for step in spec.steps]
    try:
        idx = ids.index(step_id)
    except ValueError:
        return None
    if idx + 1 < len(ids):
        return ids[idx + 1]
    return None
