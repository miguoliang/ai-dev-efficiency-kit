from __future__ import annotations

import pytest

from efficiency_kit.config import Settings, reset_settings
from efficiency_kit.telemetry.recorder import reset_usage


@pytest.fixture
def settings(tmp_path) -> Settings:
    reset_settings()
    reset_usage()
    return Settings(
        llm_provider="mock",
        kb_db=tmp_path / "kb.sqlite3",
        audit_log=tmp_path / "audit.jsonl",
        fail_on="blocker",
        max_pr_files=4,
        max_pr_lines=40,
    )


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    monkeypatch.setenv("EFFICIENCY_KIT_LLM_PROVIDER", "mock")
    monkeypatch.setenv("EFFICIENCY_KIT_KB_DB", str(tmp_path / "env-kb.sqlite3"))
    monkeypatch.setenv("EFFICIENCY_KIT_AUDIT_LOG", str(tmp_path / "env-audit.jsonl"))
    reset_settings()
    reset_usage()
    yield
    reset_settings()
    reset_usage()
