"""OpenTelemetry setup: in-memory + console by default, OTLP optional."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from efficiency_kit.config import Settings, get_settings

_PROVIDER: TracerProvider | None = None
_MEMORY: InMemorySpanExporter | None = None


def setup_telemetry(settings: Settings | None = None, *, force: bool = False) -> TracerProvider:
    global _PROVIDER, _MEMORY
    if _PROVIDER is not None and not force:
        return _PROVIDER
    cfg = settings or get_settings()
    resource = Resource.create({"service.name": cfg.otel_service_name or cfg.service_name})
    provider = TracerProvider(resource=resource)
    memory = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    console = cfg.otel_console and os.environ.get("PYTEST_CURRENT_TEST") is None
    if console:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    otlp = _maybe_otlp(cfg)
    if otlp is not None:
        provider.add_span_processor(SimpleSpanProcessor(otlp))
    trace.set_tracer_provider(provider)
    _PROVIDER = provider
    _MEMORY = memory
    return provider


def _maybe_otlp(settings: Settings) -> SpanExporter | None:
    endpoint = settings.otel_exporter_otlp_endpoint
    if not endpoint:
        return None
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    except ImportError:
        return None
    return OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces")


def get_tracer():
    setup_telemetry()
    return trace.get_tracer("efficiency_kit")


def memory_exporter() -> InMemorySpanExporter | None:
    setup_telemetry()
    return _MEMORY


@contextmanager
def start_span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[Any]:
    tracer = get_tracer()
    with tracer.start_as_current_span(name) as span:
        for key, value in (attributes or {}).items():
            if value is not None:
                span.set_attribute(key, value)
        yield span
