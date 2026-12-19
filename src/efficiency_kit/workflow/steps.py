"""Transform, template, JSON-schema validation, and mock-safe actions."""

from __future__ import annotations

import json
import re
from typing import Any

PLACEHOLDER_RE = re.compile(r"\$\{([^}]+)\}")


def lookup(ctx: dict[str, Any], path: str) -> Any:
    current: Any = ctx
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def render_template(template: str, ctx: dict[str, Any]) -> str:
    def repl(match: re.Match[str]) -> str:
        value = lookup(ctx, match.group(1).strip())
        if value is None:
            return ""
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    return PLACEHOLDER_RE.sub(repl, template)


def apply_transform(assign: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, spec in assign.items():
        if isinstance(spec, str):
            out[key] = _coerce(render_template(spec, ctx))
        elif isinstance(spec, dict) and "from" in spec:
            value = lookup(ctx, str(spec["from"]))
            out[key] = _apply_ops(value, spec)
        else:
            out[key] = spec
    return out


def _apply_ops(value: Any, spec: dict[str, Any]) -> Any:
    result = value
    as_type = spec.get("as")
    if as_type == "int":
        result = int(result or 0)
    elif as_type == "float":
        result = float(result or 0)
    elif as_type == "str":
        result = "" if result is None else str(result)
    elif as_type == "lower":
        result = str(result or "").lower()
    if "gte" in spec:
        return float(result or 0) >= float(spec["gte"])
    if "lte" in spec:
        return float(result or 0) <= float(spec["lte"])
    return result


def _coerce(value: str) -> Any:
    lowered = value.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if re.fullmatch(r"-?\d+", value.strip()):
        return int(value.strip())
    if re.fullmatch(r"-?\d+\.\d+", value.strip()):
        return float(value.strip())
    return value


def validate_json(payload: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = schema.get("required") or []
    props = schema.get("properties") or {}
    for key in required:
        if key not in payload:
            errors.append(f"missing required field: {key}")
            continue
        expected = (props.get(key) or {}).get("type")
        if expected and not _type_ok(payload[key], expected):
            errors.append(f"field {key} expected {expected}")
    return errors


def _type_ok(value: Any, expected: str) -> bool:
    mapping = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "object": dict,
        "array": list,
    }
    typ = mapping.get(expected)
    if typ is None:
        return True
    if expected == "number" and isinstance(value, bool):
        return False
    if expected == "integer" and isinstance(value, bool):
        return False
    return isinstance(value, typ)


def run_action(name: str, params: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    rendered = {
        key: render_template(str(val), ctx) if isinstance(val, str) else val
        for key, val in params.items()
    }
    if name == "notify":
        return {
            "channel": rendered.get("channel", "log"),
            "message": rendered.get("message", ""),
            "sent": True,
        }
    if name == "create_ticket":
        return {
            "ticket_id": "TCK-MOCK-001",
            "title": rendered.get("title", "ticket"),
            "created": True,
        }
    if name == "queue_human_review":
        return {"queued": True, "queue": rendered.get("queue", "eng-review")}
    if name == "approve_release":
        return {"approved": True, "tag": rendered.get("tag", "next")}
    if name == "block_release":
        return {"approved": False, "reason": rendered.get("reason", "policy")}
    if name == "observe":
        return {"watch": True, "window_minutes": rendered.get("window_minutes", 15)}
    return {"action": name, "params": rendered, "ok": True}
