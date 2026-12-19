"""Combine static rules and the LLM reviewer into one quality gate."""

from __future__ import annotations

from efficiency_kit.config import Settings, get_settings
from efficiency_kit.llm import get_llm
from efficiency_kit.llm.base import LLMClient
from efficiency_kit.models import Finding, ReviewReport
from efficiency_kit.review.diff import parse_unified_diff
from efficiency_kit.review.llm_reviewer import llm_findings
from efficiency_kit.review.report import decide_passed
from efficiency_kit.review.rules import apply_static_rules
from efficiency_kit.telemetry.otel import start_span
from efficiency_kit.telemetry.recorder import bump


class ReviewEngine:
    def __init__(self, settings: Settings | None = None, llm: LLMClient | None = None) -> None:
        self.settings = settings or get_settings()
        self.llm = llm or get_llm(self.settings)

    def review(self, patch: str, title: str = "AI code review") -> ReviewReport:
        with start_span("review.diff", {"files_hint": patch.count("diff --git")}):
            parsed = parse_unified_diff(patch)
            static = apply_static_rules(parsed, self.settings)
            summary, llm_items = llm_findings(parsed, self.llm, patch)
            merged = _dedupe(static + llm_items)
            report = ReviewReport(
                title=title,
                summary=summary,
                findings=merged,
                files_changed=parsed.files_changed,
                lines_added=parsed.lines_added,
                lines_removed=parsed.lines_removed,
                tests_touched=parsed.tests_touched(),
                provider=self.llm.provider,
                fail_on=self.settings.fail_on,
            )
            report.passed = decide_passed(report, self.settings.fail_on)
            bump("reviews_run")
            bump("blockers_caught", report.blocker_count)
            return report


def review_patch(
    patch: str,
    *,
    title: str = "AI code review",
    settings: Settings | None = None,
    llm: LLMClient | None = None,
) -> ReviewReport:
    return ReviewEngine(settings=settings, llm=llm).review(patch, title=title)


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, str | None, int | None, str]] = set()
    out: list[Finding] = []
    for item in findings:
        key = (item.rule_id, item.file, item.line, item.message)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out
