"""Runtime settings. Mock LLM is the default; real backends are opt-in."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

FailOn = Literal["blocker", "warning", "never"]
LLMProvider = Literal["mock", "openai", "litellm", "anthropic"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EFFICIENCY_KIT_",
        env_file=".env",
        extra="ignore",
    )

    llm_provider: LLMProvider = "mock"
    fail_on: FailOn = "blocker"
    kb_db: Path = Field(default=Path(".efficiency_kit/kb.sqlite3"))
    audit_log: Path = Field(default=Path(".efficiency_kit/mcp-audit.jsonl"))
    max_pr_files: int = 30
    max_pr_lines: int = 800
    rrf_k: int = 60
    embedding_dim: int = 256
    confidence_threshold: float = 0.7
    mcp_default_role: str = "admin"
    service_name: str = "efficiency-kit"
    otel_console: bool = True

    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="https://api.openai.com/v1",
        validation_alias="OPENAI_BASE_URL",
    )
    openai_model: str = Field(default="gpt-4o-mini", validation_alias="OPENAI_MODEL")

    anthropic_api_key: str | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(
        default="claude-3-5-sonnet-latest",
        validation_alias="ANTHROPIC_MODEL",
    )

    litellm_api_base: str | None = Field(default=None, validation_alias="LITELLM_API_BASE")
    litellm_api_key: str | None = Field(default=None, validation_alias="LITELLM_API_KEY")
    litellm_model: str = Field(default="gpt-4o-mini", validation_alias="LITELLM_MODEL")

    otel_exporter_otlp_endpoint: str | None = Field(
        default=None,
        validation_alias="OTEL_EXPORTER_OTLP_ENDPOINT",
    )
    otel_service_name: str = Field(
        default="efficiency-kit",
        validation_alias="OTEL_SERVICE_NAME",
    )

    langfuse_host: str | None = Field(default=None, validation_alias="LANGFUSE_HOST")
    langfuse_public_key: str | None = Field(default=None, validation_alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str | None = Field(default=None, validation_alias="LANGFUSE_SECRET_KEY")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:
    get_settings.cache_clear()
