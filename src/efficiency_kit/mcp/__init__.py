"""JSON-RPC MCP server subset for engineering-efficiency tools."""

from __future__ import annotations

from efficiency_kit.mcp.server import MCPServer, handle_message

__all__ = ["MCPServer", "handle_message"]
