from __future__ import annotations

from efficiency_kit.paths import workflows_dir
from efficiency_kit.workflow import run_workflow


def test_incident_high_confidence_pages(settings):
    run = run_workflow(
        workflows_dir() / "incident_triage.yaml",
        {
            "alert_name": "redis-timeout",
            "service": "payment-svc",
            "error_count": 14,
            "message": "Timeout connecting to redis",
        },
        settings=settings,
    )
    assert run.status == "completed"
    ids = [step["id"] for step in run.steps]
    assert "decide" in ids
    assert "page_oncall" in ids
    decide = next(step for step in run.steps if step["id"] == "decide")
    assert decide["output"]["action"] == "page_oncall"
    assert decide["confidence"] >= 0.7


def test_incident_low_confidence_falls_back_to_human(settings):
    run = run_workflow(
        workflows_dir() / "incident_triage.yaml",
        {
            "alert_name": "rare-blip",
            "service": "payment-svc",
            "error_count": 1,
            "message": "one-off error",
        },
        settings=settings,
    )
    assert run.status == "needs_human"
    assert run.steps[-1]["id"] == "human_review"
    decide = next(step for step in run.steps if step["id"] == "decide")
    assert decide["status"] == "needs_human"
    assert decide["output"].get("fallback") is True


def test_release_branch_go_and_hold(settings):
    go = run_workflow(
        workflows_dir() / "release_readiness.yaml",
        {
            "service": "payment-svc",
            "tests_passed": True,
            "coverage": 0.91,
            "open_blockers": 0,
            "changelog_updated": True,
        },
        settings=settings,
    )
    assert go.status == "completed"
    assert go.steps[-1]["id"] == "approve"
    assert go.steps[-1]["output"]["approved"] is True

    hold = run_workflow(
        workflows_dir() / "release_readiness.yaml",
        {
            "service": "payment-svc",
            "tests_passed": True,
            "coverage": 0.72,
            "open_blockers": 0,
            "changelog_updated": True,
        },
        settings=settings,
    )
    assert hold.status == "needs_human"
    assert hold.steps[-1]["id"] == "human_review"


def test_release_blockers_take_no_go_branch(settings):
    run = run_workflow(
        workflows_dir() / "release_readiness.yaml",
        {
            "service": "payment-svc",
            "tests_passed": False,
            "coverage": 0.99,
            "open_blockers": 2,
            "changelog_updated": False,
        },
        settings=settings,
    )
    assert run.steps[-1]["id"] == "block"
    assert run.steps[-1]["output"]["approved"] is False
