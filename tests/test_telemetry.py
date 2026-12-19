from __future__ import annotations

from efficiency_kit.llm.mock import MockLLMClient
from efficiency_kit.telemetry.recorder import record_usage, reset_usage, usage_snapshot
from efficiency_kit.telemetry.roi import generate_roi_report, render_roi_markdown


def test_roi_report_is_labeled_as_sample():
    reset_usage()
    result = MockLLMClient().complete("TASK:REVIEW\nunified diff\n", workflow="code_review")
    record_usage(result.usage)
    report = generate_roi_report(reviews_run=4, blockers_caught=3, workflows_run=2)
    assert "not a third-party benchmark" in report.dataset_label
    assert report.reviews_run == 4
    assert report.token_spend_usd >= 0
    markdown = render_roi_markdown(report)
    assert "sample" in markdown.lower()
    assert "code_review" in markdown
    assert usage_snapshot()


def test_mock_llm_is_deterministic():
    client = MockLLMClient()
    a = client.complete("TASK:REVIEW\neval(\n+++ b/app.py\n")
    b = client.complete("TASK:REVIEW\neval(\n+++ b/app.py\n")
    assert a.content == b.content
    assert a.parsed == b.parsed
