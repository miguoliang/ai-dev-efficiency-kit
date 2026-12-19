from __future__ import annotations

from efficiency_kit.mcp.server import MCPServer
from efficiency_kit.paths import samples_dir


def test_initialize_list_and_call(settings):
    server = MCPServer(settings=settings, role="admin")
    init = server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"role": "admin"}}
    )
    assert init["result"]["protocolVersion"] == "2024-11-05"
    assert init["result"]["serverInfo"]["name"] == "efficiency-kit"

    listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    names = {item["name"] for item in listed["result"]["tools"]}
    assert names == {"kb.search", "review.diff", "aiops.triage", "metrics.roi_summary"}

    patch = (samples_dir() / "diffs" / "pr.patch").read_text(encoding="utf-8")
    called = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "review.diff", "arguments": {"patch": patch}},
        }
    )
    assert called["result"]["isError"] is False
    assert "blocker" in called["result"]["content"][0]["text"]
    assert settings.audit_log.is_file()
    audit = settings.audit_log.read_text(encoding="utf-8")
    assert "tools/call" in audit
    assert "args_sha256" in audit


def test_role_allowlist_denies_tool(settings):
    server = MCPServer(settings=settings, role="reviewer")
    server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"role": "reviewer"}}
    )
    denied = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "aiops.triage", "arguments": {"logs": "x"}},
        }
    )
    assert denied["error"]["code"] == -32001
    listed = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}})
    names = {item["name"] for item in listed["result"]["tools"]}
    assert "aiops.triage" not in names
    assert "review.diff" in names


def test_kb_search_and_roi_tools(settings):
    server = MCPServer(settings=settings, role="analyst")
    server.handle(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"role": "analyst"}}
    )
    search = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "kb.search", "arguments": {"query": "redis timeout"}},
        }
    )
    assert search["result"]["isError"] is False
    roi = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "metrics.roi_summary", "arguments": {}},
        }
    )
    assert "sample synthetic dataset" in roi["result"]["content"][0]["text"]
