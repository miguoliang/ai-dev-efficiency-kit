"""Command-line entrypoint for review, KB, workflows, AIOps, MCP, and the API."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from efficiency_kit.aiops import triage_logs
from efficiency_kit.config import get_settings
from efficiency_kit.kb import KnowledgeBase
from efficiency_kit.mcp.server import MCPServer
from efficiency_kit.paths import workflows_dir
from efficiency_kit.review import render_markdown, review_exit_code, review_patch
from efficiency_kit.telemetry.roi import generate_roi_report, render_roi_markdown
from efficiency_kit.workflow import run_workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="efficiency-kit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    review_p = sub.add_parser("review", help="Review a unified diff")
    review_p.add_argument("--diff-file", type=Path, required=True)
    review_p.add_argument("--title", default="AI code review")
    review_p.add_argument("--json-out", type=Path)
    review_p.add_argument("--md-out", type=Path)

    idx = sub.add_parser("kb-index", help="Incrementally index a tree")
    idx.add_argument("--root", type=Path, required=True)
    idx.add_argument("--db", type=Path)

    query = sub.add_parser("kb-query", help="Query the knowledge base")
    query.add_argument("--query", required=True)
    query.add_argument("--db", type=Path)
    query.add_argument("--limit", type=int, default=5)

    wf = sub.add_parser("workflow", help="Run a YAML workflow")
    wf.add_argument("--name", required=True)
    wf.add_argument("--input-json", type=Path)

    triage = sub.add_parser("triage", help="Cluster production logs")
    triage.add_argument("--log-file", type=Path, required=True)

    sub.add_parser("roi", help="Print the sample ROI report")

    mcp = sub.add_parser("mcp", help="Serve MCP JSON-RPC on stdin/stdout")
    mcp.add_argument("--role", default=None)

    serve = sub.add_parser("serve", help="Run the FastAPI service")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=8080)

    args = parser.parse_args(argv)
    settings = get_settings()

    if args.cmd == "review":
        patch = args.diff_file.read_text(encoding="utf-8")
        report = review_patch(patch, title=args.title, settings=settings)
        markdown = render_markdown(report)
        if args.json_out:
            args.json_out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        if args.md_out:
            args.md_out.write_text(markdown, encoding="utf-8")
        sys.stdout.write(markdown)
        return review_exit_code(report)

    if args.cmd == "kb-index":
        kb = KnowledgeBase(db_path=args.db, settings=settings)
        stats = kb.index_path(args.root)
        kb.close()
        sys.stdout.write(json.dumps(stats.__dict__, indent=2) + "\n")
        return 0

    if args.cmd == "kb-query":
        kb = KnowledgeBase(db_path=args.db, settings=settings)
        hits = kb.search(args.query, limit=args.limit)
        kb.close()
        sys.stdout.write(
            json.dumps([{"ref": hit.citation.ref(), **hit.model_dump()} for hit in hits], indent=2)
            + "\n"
        )
        return 0

    if args.cmd == "workflow":
        path = workflows_dir() / f"{args.name}.yaml"
        inputs = json.loads(args.input_json.read_text(encoding="utf-8")) if args.input_json else {}
        result = run_workflow(path, inputs, settings=settings)
        sys.stdout.write(result.model_dump_json(indent=2) + "\n")
        return 0 if result.status != "failed" else 1

    if args.cmd == "triage":
        clusters = triage_logs(args.log_file.read_text(encoding="utf-8"))
        sys.stdout.write(json.dumps([c.model_dump() for c in clusters], indent=2) + "\n")
        return 0

    if args.cmd == "roi":
        report = generate_roi_report()
        sys.stdout.write(render_roi_markdown(report))
        return 0

    if args.cmd == "mcp":
        MCPServer(settings=settings, role=args.role).serve_stdio()
        return 0

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("efficiency_kit.api.app:app", host=args.host, port=args.port, reload=False)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
