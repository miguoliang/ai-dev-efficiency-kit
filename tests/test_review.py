from __future__ import annotations

from pathlib import Path

from efficiency_kit.paths import samples_dir
from efficiency_kit.review import render_markdown, review_exit_code, review_patch
from efficiency_kit.review.diff import parse_unified_diff
from efficiency_kit.review.report import decide_passed


def test_parse_unified_diff_tracks_new_lines():
    patch = (samples_dir() / "diffs" / "pr.patch").read_text(encoding="utf-8")
    parsed = parse_unified_diff(patch)
    assert parsed.files_changed == 1
    assert parsed.lines_added > 0
    added = parsed.files[0].added_text()
    assert "eval(" in added
    assert "AKIAIOSFODNN7EXAMPLE" in added


def test_static_and_llm_review_flags_blockers(settings):
    patch = (samples_dir() / "diffs" / "pr.patch").read_text(encoding="utf-8")
    report = review_patch(patch, settings=settings)
    rule_ids = {item.rule_id for item in report.findings}
    assert "static.aws_access_key" in rule_ids
    assert "static.openai_key" in rule_ids
    assert "static.eval" in rule_ids
    assert "static.sql_inject" in rule_ids
    assert "static.missing_tests" in rule_ids
    assert "static.generic_password" in rule_ids
    assert report.blocker_count >= 1
    assert report.passed is False
    assert review_exit_code(report) == 1
    markdown = render_markdown(report)
    assert "blocker" in markdown
    assert "charge.py" in markdown


def test_clean_patch_passes_when_tests_present(settings):
    patch = (samples_dir() / "diffs" / "clean.patch").read_text(encoding="utf-8")
    report = review_patch(patch, settings=settings)
    assert report.tests_touched is True
    assert report.blocker_count == 0
    assert report.passed is True
    assert review_exit_code(report) == 0


def test_oversized_pr_warning(settings):
    files = []
    for idx in range(6):
        files.append(
            "\n".join(
                [
                    f"diff --git a/src/f{idx}.py b/src/f{idx}.py",
                    f"--- a/src/f{idx}.py",
                    f"+++ b/src/f{idx}.py",
                    "@@ -1,1 +1,2 @@",
                    " keep",
                    f"+print({idx})",
                ]
            )
        )
    report = review_patch("\n".join(files), settings=settings)
    assert any(item.rule_id == "static.oversized_files" for item in report.findings)


def test_fail_on_warning_policy(settings):
    settings.fail_on = "warning"
    patch = (samples_dir() / "diffs" / "clean.patch").read_text(encoding="utf-8")
    report = review_patch(patch, settings=settings)
    # clean patch may still have info findings; warnings should be empty
    assert decide_passed(report, "never") is True
    assert report.warning_count == 0


def test_line_references_point_at_added_eval():
    patch = Path(samples_dir() / "diffs" / "pr.patch").read_text(encoding="utf-8")
    report = review_patch(patch)
    eval_hits = [item for item in report.findings if item.rule_id == "static.eval"]
    assert eval_hits
    assert eval_hits[0].file == "src/payments/charge.py"
    assert eval_hits[0].line is not None
    assert eval_hits[0].line >= 1
