"""Structured JSONL audit log for MCP calls."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.records: list[dict[str, Any]] = []

    def write(
        self,
        *,
        role: str,
        method: str,
        tool: str | None,
        arguments: dict[str, Any] | None,
        status: str,
        error: str | None = None,
    ) -> dict[str, Any]:
        record = {
            "ts": datetime.now(UTC).isoformat(),
            "role": role,
            "method": method,
            "tool": tool,
            "args_sha256": _hash_args(arguments or {}),
            "status": status,
            "error": error,
        }
        self.records.append(record)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record


def _hash_args(arguments: dict[str, Any]) -> str:
    blob = json.dumps(arguments, sort_keys=True, ensure_ascii=False, default=str)
    return sha256(blob.encode("utf-8")).hexdigest()
