from __future__ import annotations

from fastapi.testclient import TestClient

from efficiency_kit.api.app import create_app
from efficiency_kit.paths import samples_dir


def test_health_and_all_v1_routes(settings):
    client = TestClient(create_app(settings))
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["provider"] == "mock"

    patch = (samples_dir() / "diffs" / "pr.patch").read_text(encoding="utf-8")
    review = client.post("/v1/review", json={"patch": patch, "title": "api"})
    assert review.status_code == 200
    body = review.json()
    assert body["exit_code"] == 1
    assert body["report"]["blocker_count"] >= 1
    assert "blocker" in body["markdown"]

    kb = client.post("/v1/kb/query", json={"query": "redis timeout", "limit": 3})
    assert kb.status_code == 200
    assert kb.json()["hits"]
    assert ":" in kb.json()["hits"][0]["citation_ref"]

    wf = client.post(
        "/v1/workflows/run",
        json={
            "name": "incident_triage",
            "inputs": {
                "alert_name": "redis-timeout",
                "service": "payment-svc",
                "error_count": 14,
                "message": "Timeout connecting to redis",
            },
        },
    )
    assert wf.status_code == 200
    assert wf.json()["status"] == "completed"

    logs = (samples_dir() / "logs" / "app.log").read_text(encoding="utf-8")
    triage = client.post("/v1/aiops/triage", json={"logs": logs})
    assert triage.status_code == 200
    assert triage.json()["clusters"]

    roi = client.get("/v1/metrics/roi")
    assert roi.status_code == 200
    assert "sample synthetic dataset" in roi.json()["report"]["dataset_label"]


def test_unknown_workflow_is_404(settings):
    client = TestClient(create_app(settings))
    response = client.post("/v1/workflows/run", json={"name": "missing", "inputs": {}})
    assert response.status_code == 404
