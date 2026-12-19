"""Pluggable LLM reviewer. Mock is deterministic; live adapters are optional."""

from __future__ import annotations

from typing import Any

from efficiency_kit.llm.base import LLMClient
from efficiency_kit.models import Finding, Severity
from efficiency_kit.review.diff import ParsedDiff
from efficiency_kit.telemetry.recorder import record_usage

REVIEW_SYSTEM = (
    "TASK:REVIEW\nYou are a senior code reviewer. Return JSON with keys "
    "summary and findings (rule_id, severity, message, file, line, source)."
)


def llm_findings(parsed: ParsedDiff, llm: LLMClient, patch: str) -> tuple[str, list[Finding]]:
    prompt = (
        "Review this unified diff. Flag secrets, eval/exec, SQL injection, "
        "and missing tests. Cite file and line when possible.\n\n"
        f"{patch[:12000]}"
    )
    result = llm.complete(prompt, system=REVIEW_SYSTEM, workflow="code_review")
    record_usage(result.usage)
    payload = result.parsed or {}
    summary = str(payload.get("summary") or result.content[:240])
    findings: list[Finding] = []
    for raw in payload.get("findings") or []:
        if not isinstance(raw, dict):
            continue
        findings.append(_finding_from_dict(raw))
    if not findings and parsed.files:
        findings.append(
            Finding(
                rule_id="llm.empty",
                severity=Severity.INFO,
                message="LLM reviewer returned no structured findings.",
                source="llm",
            )
        )
    return summary, findings


def _finding_from_dict(raw: dict[str, Any]) -> Finding:
    severity_raw = str(raw.get("severity") or "info").lower()
    try:
        severity = Severity(severity_raw)
    except ValueError:
        severity = Severity.INFO
    line = raw.get("line")
    return Finding(
        rule_id=str(raw.get("rule_id") or "llm.generic"),
        severity=severity,
        message=str(raw.get("message") or "LLM finding"),
        file=raw.get("file"),
        line=int(line) if line is not None and str(line).isdigit() else None,
        source="llm",
        evidence=raw.get("evidence"),
    )
