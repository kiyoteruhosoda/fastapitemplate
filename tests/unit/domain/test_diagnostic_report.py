"""Diagnostic reports: cutting long strings and the retention period (ADR-0109)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from bounded_contexts.diagnostics.domain import limits
from bounded_contexts.diagnostics.domain.entities.diagnostic_report import (
    AppBuild,
    DeviceProfile,
    DiagnosticSubmission,
    LogLine,
    ReportReason,
)
from bounded_contexts.diagnostics.domain.value_objects.retention import DiagnosticsRetention

_NOW = datetime(2026, 11, 29, 12, 0, 0)


def _submission(message: str, comment: str | None) -> DiagnosticSubmission:
    return DiagnosticSubmission(
        report_id="8c1d2f8e-1f7b-4d55-9d61-0d6f4b9f0a11",
        reason=ReportReason.ERROR,
        occurred_at=_NOW,
        app=AppBuild(name="a" * 500, version="1.0.0"),
        device=DeviceProfile(platform="android", model="m" * 500),
        logs=(LogLine(timestamp=_NOW, level="warning", message=message, stack_trace=None),),
        comment=comment,
    )


def test_long_strings_are_cut_to_their_limits() -> None:
    clipped = _submission("x" * 10_000, "c" * 3000).clipped()

    assert len(clipped.logs[0].message) == limits.LOG_MESSAGE_MAX_LENGTH
    assert len(clipped.comment or "") == limits.COMMENT_MAX_LENGTH
    assert len(clipped.app.name) == limits.APP_NAME_MAX_LENGTH
    assert len(clipped.device.model or "") == limits.DEVICE_MODEL_MAX_LENGTH


def test_short_values_and_missing_ones_stay_as_they_are() -> None:
    original = _submission("short", None)
    clipped = original.clipped()

    assert clipped.logs[0] == original.logs[0]
    assert clipped.comment is None
    assert clipped.device.os_version is None


def test_the_reasons_are_the_ones_the_apps_send() -> None:
    assert [reason.value for reason in ReportReason] == ["manual", "crash", "error"]


def test_reports_older_than_the_retention_are_cut_off() -> None:
    assert DiagnosticsRetention(days=30).cutoff(_NOW) == _NOW - timedelta(days=30)


@pytest.mark.parametrize("days", [0, -1])
def test_zero_or_less_keeps_everything(days: int) -> None:
    assert DiagnosticsRetention(days=days).cutoff(_NOW) is None
