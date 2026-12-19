"""OpenTelemetry spans, optional Langfuse hook, and ROI reporting."""

from __future__ import annotations

from efficiency_kit.telemetry.otel import get_tracer, setup_telemetry, start_span
from efficiency_kit.telemetry.recorder import record_usage, reset_usage, usage_snapshot
from efficiency_kit.telemetry.roi import generate_roi_report, render_roi_markdown

__all__ = [
    "generate_roi_report",
    "get_tracer",
    "record_usage",
    "render_roi_markdown",
    "reset_usage",
    "setup_telemetry",
    "start_span",
    "usage_snapshot",
]
