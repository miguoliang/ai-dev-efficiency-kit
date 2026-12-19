"""Cluster error bursts from structured / semi-structured production logs."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import UTC, datetime

from efficiency_kit.aiops.runbooks import RUNBOOKS
from efficiency_kit.models import AnomalyCluster, Severity
from efficiency_kit.telemetry.otel import start_span
from efficiency_kit.telemetry.recorder import bump

LINE_RE = re.compile(
    r"^(?P<ts>\S+)\s+(?P<level>ERROR|WARN|WARNING|INFO|DEBUG)\s+"
    r"(?P<service>[\w.-]+)\s+(?P<msg>.*)$"
)

SIGNATURE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("redis_timeout", re.compile(r"redis|timeout connecting", re.I)),
    ("oom", re.compile(r"out of memory|outofmemory|\boomed\b|Cannot allocate memory", re.I)),
    ("upstream_5xx", re.compile(r"\b5\d\d\b|bad gateway|upstream", re.I)),
    ("auth_fail", re.compile(r"unauthorized|invalid token|authentication", re.I)),
]


def triage_logs(text: str, *, min_burst: int = 3) -> list[AnomalyCluster]:
    with start_span("aiops.triage"):
        bump("triage_runs")
        buckets: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            parsed = _parse(line)
            key = (parsed["service"], parsed["signature"])
            buckets[key].append((parsed["ts"], parsed["msg"]))
        clusters: list[AnomalyCluster] = []
        for (service, signature), events in buckets.items():
            if len(events) < min_burst and signature == "generic_error":
                continue
            if not events:
                continue
            runbook = RUNBOOKS.get(signature, RUNBOOKS["generic_error"])
            clusters.append(
                AnomalyCluster(
                    signature=signature,
                    service=service,
                    count=len(events),
                    first_seen=events[0][0],
                    last_seen=events[-1][0],
                    sample_lines=[msg for _, msg in events[:3]],
                    severity=runbook["severity"]
                    if isinstance(runbook["severity"], Severity)
                    else Severity.INFO,
                    runbook=str(runbook["title"]),
                    actions=list(runbook["actions"]),  # type: ignore[arg-type]
                )
            )
        clusters.sort(key=lambda item: (-item.count, item.service))
        return clusters


def _parse(line: str) -> dict[str, str]:
    match = LINE_RE.match(line)
    if match:
        msg = match.group("msg")
        return {
            "ts": match.group("ts"),
            "level": match.group("level"),
            "service": match.group("service"),
            "msg": msg,
            "signature": _signature(msg),
        }
    return {
        "ts": datetime.now(UTC).isoformat(),
        "level": "ERROR",
        "service": "unknown",
        "msg": line,
        "signature": _signature(line),
    }


def _signature(message: str) -> str:
    for name, pattern in SIGNATURE_RULES:
        if pattern.search(message):
            return name
    return "generic_error"
