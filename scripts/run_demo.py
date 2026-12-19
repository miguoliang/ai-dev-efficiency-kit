#!/usr/bin/env python3
"""Offline zero-key demo: exercise all five pillars and write sample reports."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from efficiency_kit.aiops import triage_logs  # noqa: E402
from efficiency_kit.config import Settings  # noqa: E402
from efficiency_kit.kb import KnowledgeBase  # noqa: E402
from efficiency_kit.mcp.server import MCPServer  # noqa: E402
from efficiency_kit.paths import samples_dir, workflows_dir  # noqa: E402
from efficiency_kit.review import render_markdown, review_patch  # noqa: E402
from efficiency_kit.telemetry.otel import setup_telemetry  # noqa: E402
from efficiency_kit.telemetry.recorder import reset_usage  # noqa: E402
from efficiency_kit.telemetry.roi import generate_roi_report, render_roi_markdown  # noqa: E402
from efficiency_kit.workflow import run_workflow  # noqa: E402


def main() -> int:
    reset_usage()
    reports = ROOT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        llm_provider="mock",
        kb_db=reports / "demo-kb.sqlite3",
        audit_log=reports / "mcp-audit.jsonl",
        fail_on="blocker",
        otel_console=False,
    )
    setup_telemetry(settings, force=True)
    if settings.kb_db.exists():
        settings.kb_db.unlink()
    samples = samples_dir()

    print("=== 1. AI code review (static + mock LLM) ===")
    dirty = review_patch(
        (samples / "diffs" / "pr.patch").read_text(encoding="utf-8"),
        title="Sample PR with secrets / eval / SQL",
        settings=settings,
    )
    clean = review_patch(
        (samples / "diffs" / "clean.patch").read_text(encoding="utf-8"),
        title="Sample clean PR",
        settings=settings,
    )
    (reports / "review-dirty.md").write_text(render_markdown(dirty), encoding="utf-8")
    (reports / "review-dirty.json").write_text(dirty.model_dump_json(indent=2), encoding="utf-8")
    (reports / "review-clean.md").write_text(render_markdown(clean), encoding="utf-8")
    print(
        f"dirty: passed={dirty.passed} blockers={dirty.blocker_count} "
        f"warnings={dirty.warning_count}"
    )
    print(f"clean: passed={clean.passed} findings={len(clean.findings)}")

    print("\n=== 2. Incremental KB RAG ===")
    kb = KnowledgeBase(db_path=settings.kb_db, settings=settings)
    first = kb.index_path(samples / "kb")
    second = kb.index_path(samples / "kb")
    hits = kb.search("Redis timeout payment-svc session cache", limit=3)
    kb.close()
    print(f"index: scanned={first.scanned} updated={first.updated} skipped_second={second.skipped}")
    for hit in hits:
        print(f"  {hit.citation.ref()}  rrf={hit.rrf:.4f}  {hit.citation.snippet[:80]}")
    (reports / "kb-hits.json").write_text(
        json.dumps(
            [{"ref": h.citation.ref(), **h.model_dump()} for h in hits],
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\n=== 3. Workflow engine ===")
    incident_hot = run_workflow(
        workflows_dir() / "incident_triage.yaml",
        {
            "alert_name": "redis-timeout",
            "service": "payment-svc",
            "error_count": 14,
            "message": "Timeout connecting to redis",
        },
        settings=settings,
    )
    incident_cold = run_workflow(
        workflows_dir() / "incident_triage.yaml",
        {
            "alert_name": "rare-blip",
            "service": "payment-svc",
            "error_count": 1,
            "message": "one-off error",
        },
        settings=settings,
    )
    release_go = run_workflow(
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
    release_hold = run_workflow(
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
    print(f"incident hot: {incident_hot.status} -> {incident_hot.steps[-1]['id']}")
    print(f"incident cold (fallback): {incident_cold.status} -> {incident_cold.steps[-1]['id']}")
    print(f"release go: {release_go.status} -> {release_go.steps[-1]['id']}")
    print(f"release hold: {release_hold.status} -> {release_hold.steps[-1]['id']}")
    (reports / "workflow-incident-hot.json").write_text(
        incident_hot.model_dump_json(indent=2), encoding="utf-8"
    )
    (reports / "workflow-release-hold.json").write_text(
        release_hold.model_dump_json(indent=2), encoding="utf-8"
    )

    print("\n=== 4. AIOps triage ===")
    clusters = triage_logs((samples / "logs" / "app.log").read_text(encoding="utf-8"))
    for cluster in clusters:
        print(f"  {cluster.service} {cluster.signature} n={cluster.count} -> {cluster.runbook}")
    (reports / "aiops.json").write_text(
        json.dumps([c.model_dump() for c in clusters], indent=2),
        encoding="utf-8",
    )

    print("\n=== 5. MCP JSON-RPC + ROI telemetry ===")
    server = MCPServer(settings=settings, role="admin")
    init = server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"role": "admin"}}
    )
    listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    roi_call = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "metrics.roi_summary", "arguments": {}},
        }
    )
    print(f"mcp initialize: {init['result']['serverInfo']}")
    tools = [item["name"] for item in listed["result"]["tools"]]
    print(f"mcp tools: {tools}")
    print(f"mcp roi error? {roi_call.get('error')}")

    report = generate_roi_report()
    (reports / "roi.md").write_text(render_roi_markdown(report), encoding="utf-8")
    (reports / "roi.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(render_roi_markdown(report))
    print(f"\nReports written to {reports}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
