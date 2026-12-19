from __future__ import annotations

from efficiency_kit.aiops import triage_logs
from efficiency_kit.models import Severity
from efficiency_kit.paths import samples_dir


def test_clusters_error_bursts_and_maps_runbooks():
    logs = (samples_dir() / "logs" / "app.log").read_text(encoding="utf-8")
    clusters = triage_logs(logs)
    by_sig = {item.signature: item for item in clusters}
    assert by_sig["redis_timeout"].count >= 5
    assert by_sig["redis_timeout"].service == "payment-svc"
    assert by_sig["redis_timeout"].severity == Severity.BLOCKER
    assert "Fail over" in " ".join(by_sig["redis_timeout"].actions)
    assert by_sig["oom"].service == "checkout-svc"
    assert by_sig["oom"].count >= 3
    assert by_sig["upstream_5xx"].count >= 3
    assert by_sig["auth_fail"].runbook


def test_generic_sparse_errors_are_ignored():
    logs = "\n".join(
        [
            "2026-01-01T00:00:00Z ERROR demo-svc something unique happened",
            "2026-01-01T00:00:01Z INFO demo-svc all good",
        ]
    )
    assert triage_logs(logs, min_burst=3) == []
