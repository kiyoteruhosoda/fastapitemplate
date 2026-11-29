"""What the app sent, as validated plain values (the presentation layer builds these from the request)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AppInput:
    name: str
    version: str
    build_number: str | None
    git_commit: str | None
    build_date: str | None
    flutter_version: str | None
    dart_version: str | None
    is_debug: bool


@dataclass(frozen=True)
class DeviceInput:
    platform: str
    os_version: str | None
    model: str | None
    locale: str | None
    time_zone: str | None


@dataclass(frozen=True)
class LogLineInput:
    #: Naive UTC
    timestamp: datetime
    level: str
    message: str
    error: str | None
    stack_trace: str | None


@dataclass(frozen=True)
class ReportInput:
    report_id: str
    #: One of ``ReportReason`` (the schema has already refused other values)
    reason: str
    comment: str | None
    #: Naive UTC
    occurred_at: datetime
    app: AppInput
    device: DeviceInput
    installation_id: str | None
    logs: tuple[LogLineInput, ...]
