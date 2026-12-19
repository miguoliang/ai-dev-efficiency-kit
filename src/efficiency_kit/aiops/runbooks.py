"""Signature → runbook mapping for sample production error classes."""

from __future__ import annotations

from efficiency_kit.models import Severity

RUNBOOKS: dict[str, dict[str, object]] = {
    "redis_timeout": {
        "title": "Redis timeout burst",
        "severity": Severity.BLOCKER,
        "actions": [
            "Check Redis latency and connected clients",
            "Fail over to the replica if the primary is partitioned",
            "Page the datastore on-call if error rate stays elevated for 2 minutes",
        ],
    },
    "oom": {
        "title": "Process out-of-memory",
        "severity": Severity.BLOCKER,
        "actions": [
            "Inspect container memory limit vs. RSS",
            "Roll a canary with a higher limit or reduced cache",
            "Dump heap of a surviving replica before recycling",
        ],
    },
    "upstream_5xx": {
        "title": "Upstream 5xx cascade",
        "severity": Severity.WARNING,
        "actions": [
            "Identify the upstream from the error signature",
            "Enable the circuit breaker / fallback cache",
            "Open a ticket with the owning team",
        ],
    },
    "auth_fail": {
        "title": "Authentication failure spike",
        "severity": Severity.WARNING,
        "actions": [
            "Differentiate credential stuffing vs. IdP outage",
            "Rate-limit the login route",
            "Notify identity on-call if IdP health is degraded",
        ],
    },
    "generic_error": {
        "title": "Unclassified error cluster",
        "severity": Severity.INFO,
        "actions": [
            "Capture a representative stack trace",
            "Search the engineering KB for the exception class",
            "File a ticket if the cluster repeats",
        ],
    },
}
