"""JSON + Markdown review reports and CI exit-code policy."""

from __future__ import annotations

from efficiency_kit.config import FailOn
from efficiency_kit.models import ReviewReport, Severity


def decide_passed(report: ReviewReport, fail_on: FailOn) -> bool:
    if fail_on == "never":
        return True
    if fail_on == "warning":
        return report.blocker_count == 0 and report.warning_count == 0
    return report.blocker_count == 0


def review_exit_code(report: ReviewReport) -> int:
    return 0 if report.passed else 1


def render_markdown(report: ReviewReport) -> str:
    lines = [
        f"# {report.title}",
        "",
        f"**Result:** {'PASS' if report.passed else 'FAIL'}  ",
        f"**Provider:** `{report.provider}`  ",
        f"**Fail on:** `{report.fail_on}`  ",
        f"**Files:** {report.files_changed} · **+{report.lines_added}/-{report.lines_removed}**  ",
        f"**Tests touched:** {'yes' if report.tests_touched else 'no'}",
        "",
        report.summary,
        "",
        "## Findings",
        "",
    ]
    if not report.findings:
        lines.append("_No findings._")
        return "\n".join(lines) + "\n"
    lines.extend(
        [
            "| Severity | Rule | Location | Message |",
            "|---|---|---|---|",
        ]
    )
    order = {Severity.BLOCKER: 0, Severity.WARNING: 1, Severity.INFO: 2}
    for item in sorted(report.findings, key=lambda finding: order[finding.severity]):
        location = item.file or "—"
        if item.file and item.line is not None:
            location = f"{item.file}:{item.line}"
        message = item.message.replace("|", "\\|")
        lines.append(f"| {item.severity.value} | `{item.rule_id}` | `{location}` | {message} |")
    lines.append("")
    return "\n".join(lines)
