"""Deterministic offline LLM. No network, no keys, stable outputs."""

from __future__ import annotations

import json
import re
from typing import Any

from efficiency_kit.llm.base import count_tokens, estimate_cost_usd, system_join
from efficiency_kit.models import LLMResult, TokenUsage


class MockLLMClient:
    provider = "mock"
    model = "mock-deterministic-v1"

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        json_schema: dict[str, Any] | None = None,
        workflow: str | None = None,
    ) -> LLMResult:
        blob = system_join(prompt, system)
        payload = _decide(blob, json_schema)
        content = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        prompt_tokens = count_tokens(blob)
        completion_tokens = count_tokens(content)
        return LLMResult(
            content=content,
            parsed=payload,
            usage=TokenUsage(
                provider=self.provider,
                model=self.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                workflow=workflow,
                cost_usd=estimate_cost_usd(self.model, prompt_tokens, completion_tokens),
            ),
            raw={"mock": True},
        )


def _decide(blob: str, json_schema: dict[str, Any] | None) -> dict[str, Any]:
    lowered = blob.lower()
    if "task:review" in lowered or "unified diff" in lowered or "code review" in lowered:
        return _review_payload(blob)
    if "task:triage" in lowered or "incident" in lowered or "error_count" in lowered:
        return _triage_payload(blob)
    if "task:release" in lowered or "release readiness" in lowered or "coverage" in lowered:
        return _release_payload(blob)
    if json_schema:
        return _schema_defaults(json_schema, blob)
    return {"ok": True, "summary": "mock response", "confidence": 0.9}


def _review_payload(blob: str) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    if re.search(r"eval\s*\(", blob):
        findings.append(
            {
                "rule_id": "llm.eval",
                "severity": "blocker",
                "message": "Dynamic eval() execution is unsafe in production paths.",
                "file": _guess_file(blob, "eval"),
                "line": _guess_line(blob, "eval"),
                "source": "llm",
            }
        )
    if "akia" in blob.lower() or "sk-" in blob or "begin private key" in blob.lower():
        findings.append(
            {
                "rule_id": "llm.secret",
                "severity": "blocker",
                "message": "Possible hardcoded credential in the diff.",
                "file": _guess_file(blob, "KEY"),
                "line": None,
                "source": "llm",
            }
        )
    if "execute(" in blob and ('f"' in blob or "format(" in blob or "%s" in blob):
        findings.append(
            {
                "rule_id": "llm.sql",
                "severity": "warning",
                "message": "SQL built from interpolated strings; prefer bound parameters.",
                "file": _guess_file(blob, "execute"),
                "line": _guess_line(blob, "execute"),
                "source": "llm",
            }
        )
    if not findings:
        findings.append(
            {
                "rule_id": "llm.summary",
                "severity": "info",
                "message": "No additional model findings beyond static rules.",
                "file": None,
                "line": None,
                "source": "llm",
            }
        )
    return {"findings": findings, "summary": "Deterministic mock review completed."}


def _triage_payload(blob: str) -> dict[str, Any]:
    count = _extract_int(blob, "error_count", default=0)
    if "timeout" in blob.lower() and count >= 10:
        return {
            "severity": "blocker",
            "action": "page_oncall",
            "confidence": 0.92,
            "reason": "Repeated timeouts match a known dependency outage signature.",
        }
    if count >= 20:
        return {
            "severity": "blocker",
            "action": "page_oncall",
            "confidence": 0.88,
            "reason": "Error burst exceeds paging threshold.",
        }
    if count <= 2:
        return {
            "severity": "info",
            "action": "observe",
            "confidence": 0.41,
            "reason": "Sparse errors; human confirmation recommended.",
        }
    return {
        "severity": "warning",
        "action": "create_ticket",
        "confidence": 0.78,
        "reason": "Elevated errors, not yet a clear outage.",
    }


def _release_payload(blob: str) -> dict[str, Any]:
    coverage = _extract_float(blob, "coverage", default=0.0)
    blockers = _extract_int(blob, "open_blockers", default=0)
    tests_passed = "true" in blob.lower() and "tests_passed" in blob.lower()
    if "tests_passed: false" in blob.lower() or "tests_passed:false" in blob.lower():
        tests_passed = False
    if re.search(r"tests_passed['\"]?\s*[:=]\s*true", blob.lower()):
        tests_passed = True
    if not tests_passed or blockers > 0:
        return {
            "verdict": "no-go",
            "action": "block_release",
            "confidence": 0.95,
            "reason": "Failing tests or open blockers remain.",
        }
    if coverage < 0.8:
        return {
            "verdict": "hold",
            "action": "human_review",
            "confidence": 0.52,
            "reason": "Coverage below the 80% policy; needs a human exception.",
        }
    return {
        "verdict": "go",
        "action": "approve_release",
        "confidence": 0.91,
        "reason": "Tests green, coverage acceptable, no open blockers.",
    }


def _schema_defaults(schema: dict[str, Any], blob: str) -> dict[str, Any]:
    props = schema.get("properties") or {}
    required = schema.get("required") or list(props)
    out: dict[str, Any] = {}
    for key in required:
        spec = props.get(key, {})
        typ = spec.get("type", "string")
        if typ == "number" or key == "confidence":
            out[key] = 0.75
        elif typ == "integer":
            out[key] = 1
        elif typ == "boolean":
            out[key] = True
        elif typ == "array":
            out[key] = []
        else:
            out[key] = "mock"
    if "confidence" in props and "confidence" not in out:
        out["confidence"] = 0.75
    if "reason" in props:
        out["reason"] = "schema-driven mock"
    out.setdefault("summary", blob[:80])
    return out


def _extract_int(blob: str, key: str, default: int) -> int:
    match = re.search(rf"{key}['\"]?\s*[:=]\s*(-?\d+)", blob, re.I)
    return int(match.group(1)) if match else default


def _extract_float(blob: str, key: str, default: float) -> float:
    match = re.search(rf"{key}['\"]?\s*[:=]\s*(-?\d+(?:\.\d+)?)", blob, re.I)
    return float(match.group(1)) if match else default


def _guess_file(blob: str, needle: str) -> str | None:
    for line in blob.splitlines():
        if needle in line and ("+++ b/" in line or line.startswith("+++")):
            return line.split("b/", 1)[-1].strip()
        if needle in line and "/" in line and line.strip().endswith(".py"):
            return line.strip().split()[-1]
    match = re.search(r"\+\+\+ b/([^\s]+)", blob)
    return match.group(1) if match else None


def _guess_line(blob: str, needle: str) -> int | None:
    current = 0
    for line in blob.splitlines():
        hunk = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
        if hunk:
            current = int(hunk.group(1))
            continue
        if line.startswith("+") and needle in line:
            return current
        if not line.startswith("-") and not line.startswith("\\") and not line.startswith("@@"):
            if line.startswith("+") or line.startswith(" "):
                current += 1
    return None
