"""JSON-RPC 2.0 MCP subset: initialize, tools/list, tools/call."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from efficiency_kit import __version__
from efficiency_kit.config import Settings, get_settings
from efficiency_kit.mcp.audit import AuditLog
from efficiency_kit.mcp.rbac import ALL_TOOLS, allowed_tools, is_allowed
from efficiency_kit.mcp.tools import TOOL_DEFINITIONS, ToolContext, call_tool
from efficiency_kit.telemetry.otel import start_span

PROTOCOL_VERSION = "2024-11-05"


class MCPServer:
    def __init__(self, settings: Settings | None = None, role: str | None = None) -> None:
        self.settings = settings or get_settings()
        self.role = role or self.settings.mcp_default_role
        self.audit = AuditLog(self.settings.audit_log)
        self.tools = ToolContext(self.settings)

    def handle(self, message: dict[str, Any]) -> dict[str, Any]:
        msg_id = message.get("id")
        method = str(message.get("method") or "")
        params = message.get("params") or {}
        try:
            result = self._dispatch(method, params)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except PermissionError as exc:
            self.audit.write(
                role=self.role,
                method=method,
                tool=params.get("name") if isinstance(params, dict) else None,
                arguments=params.get("arguments") if isinstance(params, dict) else None,
                status="denied",
                error=str(exc),
            )
            return _error(msg_id, -32001, str(exc))
        except KeyError as exc:
            return _error(msg_id, -32601, f"Method or tool not found: {exc}")
        except Exception as exc:  # noqa: BLE001 — surface as JSON-RPC error
            self.audit.write(
                role=self.role,
                method=method,
                tool=params.get("name") if isinstance(params, dict) else None,
                arguments=params.get("arguments") if isinstance(params, dict) else None,
                status="error",
                error=str(exc),
            )
            return _error(msg_id, -32000, str(exc))

    def _dispatch(self, method: str, params: dict[str, Any]) -> Any:
        if method == "initialize":
            if "role" in params:
                self.role = str(params["role"])
            self.audit.write(
                role=self.role, method=method, tool=None, arguments=params, status="ok"
            )
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "efficiency-kit", "version": __version__},
            }
        if method in {"notifications/initialized", "initialized"}:
            return {}
        if method == "tools/list":
            names = allowed_tools(self.role)
            tools = [item for item in TOOL_DEFINITIONS if item["name"] in names]
            self.audit.write(role=self.role, method=method, tool=None, arguments={}, status="ok")
            return {"tools": tools}
        if method == "tools/call":
            name = str(params.get("name") or "")
            arguments = params.get("arguments") or {}
            if name not in ALL_TOOLS:
                raise KeyError(name)
            if not is_allowed(self.role, name):
                raise PermissionError(f"role '{self.role}' is not allowed to call {name}")
            with start_span("mcp.tools/call", {"tool": name, "role": self.role}):
                result = call_tool(name, arguments, self.tools)
            self.audit.write(
                role=self.role,
                method=method,
                tool=name,
                arguments=arguments,
                status="ok",
            )
            return {
                "content": [
                    {"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}
                ],
                "isError": False,
            }
        raise KeyError(method)

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        incoming = stdin or sys.stdin
        outgoing = stdout or sys.stdout
        for line in incoming:
            line = line.strip()
            if not line:
                continue
            message = json.loads(line)
            response = self.handle(message)
            if message.get("id") is not None:
                outgoing.write(json.dumps(response, ensure_ascii=False) + "\n")
                outgoing.flush()


def handle_message(message: dict[str, Any], *, role: str | None = None) -> dict[str, Any]:
    return MCPServer(role=role).handle(message)


def _error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}
