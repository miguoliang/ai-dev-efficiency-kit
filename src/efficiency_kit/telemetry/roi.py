"""ROI report over in-process telemetry + labeled sample engineering metrics."""

from __future__ import annotations

from efficiency_kit.models import ROIReport, TokenUsage
from efficiency_kit.telemetry.recorder import counters, usage_snapshot

# Synthetic engineering-efficiency sample. Never presented as an external benchmark.
SAMPLE_CI_LEAD_TIME_MINUTES = 18.5
SAMPLE_CATCH_RATE = 0.86
SAMPLE_HOURS_SAVED_PER_REVIEW = 0.35
SAMPLE_HOURS_SAVED_PER_TRIAGE = 0.6


def generate_roi_report(
    *,
    extra_usage: list[TokenUsage] | None = None,
    reviews_run: int | None = None,
    blockers_caught: int | None = None,
    workflows_run: int | None = None,
) -> ROIReport:
    stats = counters()
    usage = usage_snapshot() + list(extra_usage or [])
    reviews = reviews_run if reviews_run is not None else stats.get("reviews_run", 0)
    blockers = blockers_caught if blockers_caught is not None else stats.get("blockers_caught", 0)
    workflows = workflows_run if workflows_run is not None else stats.get("workflows_run", 0)
    triage = stats.get("triage_runs", 0)
    token_spend = round(sum(item.cost_usd for item in usage), 6)
    hours = round(
        reviews * SAMPLE_HOURS_SAVED_PER_REVIEW + triage * SAMPLE_HOURS_SAVED_PER_TRIAGE,
        2,
    )
    catch_rate = SAMPLE_CATCH_RATE if reviews == 0 else min(1.0, blockers / max(reviews, 1))
    return ROIReport(
        ci_lead_time_minutes=SAMPLE_CI_LEAD_TIME_MINUTES,
        ai_review_catch_rate=round(catch_rate, 3),
        token_spend_usd=token_spend,
        estimated_hours_saved=hours,
        reviews_run=reviews,
        blockers_caught=blockers,
        workflows_run=workflows,
        notes=[
            "All figures combine this process's counters with a bundled synthetic sample dataset.",
            "They are not third-party industry benchmarks and must not be cited as such.",
            "Token spend uses sample unit prices for mock/offline accounting only.",
        ],
        usage=usage,
    )


def render_roi_markdown(report: ROIReport) -> str:
    lines = [
        "# Engineering / token ROI (sample data)",
        "",
        f"> {report.dataset_label}",
        "",
        f"- Generated at: `{report.generated_at.isoformat()}`",
        f"- Sample CI lead time: **{report.ci_lead_time_minutes} min**",
        f"- AI review catch rate: **{report.ai_review_catch_rate:.1%}**",
        f"- Token spend (sample prices): **${report.token_spend_usd:.4f}**",
        f"- Estimated hours saved: **{report.estimated_hours_saved}**",
        (
            f"- Reviews run: {report.reviews_run} · blockers caught: "
            f"{report.blockers_caught} · workflows: {report.workflows_run}"
        ),
        "",
        "## Notes",
        "",
    ]
    lines.extend(f"- {note}" for note in report.notes)
    lines.append("")
    if report.usage:
        lines.extend(
            [
                "## Token usage",
                "",
                "| Provider | Model | Workflow | Tokens | Cost USD |",
                "|---|---|---|---|---|",
            ]
        )
        for item in report.usage:
            lines.append(
                f"| {item.provider} | {item.model} | {item.workflow or '—'} | "
                f"{item.total_tokens} | {item.cost_usd:.6f} |"
            )
        lines.append("")
    return "\n".join(lines)
