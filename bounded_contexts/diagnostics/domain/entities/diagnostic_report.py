"""Diagnostic report (one send from an app in the quality improvement mode; ADR-0109).

The app decides what is in it (recent logs, its build, the device profile). The server adds only
who sent it (the principal) and when it arrived (UTC). Long strings are cut to the limits in
:mod:`bounded_contexts.diagnostics.domain.limits` by :meth:`DiagnosticSubmission.clipped`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from bounded_contexts.diagnostics.domain import limits
from bounded_contexts.diagnostics.domain.limits import clip, clip_optional


class ReportReason(StrEnum):
    """Why the app sent it. The value is a stable key shared with the apps and stored in the DB."""

    #: The person pressed "send now"
    MANUAL = "manual"
    #: The app crashed (sent on the next launch)
    CRASH = "crash"
    #: An error was logged
    ERROR = "error"


@dataclass(frozen=True)
class AppBuild:
    """Which build of the app sent it."""

    name: str
    version: str
    build_number: str | None = None
    git_commit: str | None = None
    build_date: str | None = None
    flutter_version: str | None = None
    dart_version: str | None = None
    is_debug: bool = False

    def clipped(self) -> AppBuild:
        return AppBuild(
            name=clip(self.name, limits.APP_NAME_MAX_LENGTH),
            version=clip(self.version, limits.APP_VERSION_MAX_LENGTH),
            build_number=clip_optional(self.build_number, limits.APP_BUILD_NUMBER_MAX_LENGTH),
            git_commit=clip_optional(self.git_commit, limits.APP_GIT_COMMIT_MAX_LENGTH),
            build_date=clip_optional(self.build_date, limits.APP_BUILD_DATE_MAX_LENGTH),
            flutter_version=clip_optional(self.flutter_version, limits.APP_TOOLCHAIN_MAX_LENGTH),
            dart_version=clip_optional(self.dart_version, limits.APP_TOOLCHAIN_MAX_LENGTH),
            is_debug=self.is_debug,
        )


@dataclass(frozen=True)
class DeviceProfile:
    """The device it ran on. No identifier of the device itself (only what helps reproduce a bug)."""

    platform: str
    os_version: str | None = None
    model: str | None = None
    locale: str | None = None
    time_zone: str | None = None

    def clipped(self) -> DeviceProfile:
        return DeviceProfile(
            platform=clip(self.platform, limits.DEVICE_PLATFORM_MAX_LENGTH),
            os_version=clip_optional(self.os_version, limits.DEVICE_OS_VERSION_MAX_LENGTH),
            model=clip_optional(self.model, limits.DEVICE_MODEL_MAX_LENGTH),
            locale=clip_optional(self.locale, limits.DEVICE_LOCALE_MAX_LENGTH),
            time_zone=clip_optional(self.time_zone, limits.DEVICE_TIME_ZONE_MAX_LENGTH),
        )


@dataclass(frozen=True)
class LogLine:
    """One line of the app's log. ``level`` is kept as sent (``verbose`` / ``debug`` / ``info`` / ...)."""

    timestamp: datetime
    level: str
    message: str
    error: str | None = None
    stack_trace: str | None = None

    def clipped(self) -> LogLine:
        return LogLine(
            timestamp=self.timestamp,
            level=clip(self.level, limits.LOG_LEVEL_MAX_LENGTH),
            message=clip(self.message, limits.LOG_MESSAGE_MAX_LENGTH),
            error=clip_optional(self.error, limits.LOG_ERROR_MAX_LENGTH),
            stack_trace=clip_optional(self.stack_trace, limits.LOG_STACK_TRACE_MAX_LENGTH),
        )


@dataclass(frozen=True)
class DiagnosticSubmission:
    """What the app sent. ``report_id`` is made by the app; a resend with the same id stores nothing new."""

    report_id: str
    reason: ReportReason
    occurred_at: datetime
    app: AppBuild
    device: DeviceProfile
    logs: tuple[LogLine, ...] = ()
    comment: str | None = None
    installation_id: str | None = None

    def clipped(self) -> DiagnosticSubmission:
        return DiagnosticSubmission(
            report_id=self.report_id,
            reason=self.reason,
            occurred_at=self.occurred_at,
            app=self.app.clipped(),
            device=self.device.clipped(),
            logs=tuple(line.clipped() for line in self.logs),
            comment=clip_optional(self.comment, limits.COMMENT_MAX_LENGTH),
            installation_id=clip_optional(self.installation_id, limits.INSTALLATION_ID_MAX_LENGTH),
        )


@dataclass(frozen=True)
class DiagnosticReport:
    """A stored report. Deleting the sender deletes their reports too (they hold that person's logs)."""

    id: int
    sender_user_id: int
    #: The sender's display name (for the admin screen)
    sender_name: str
    received_at: datetime
    submission: DiagnosticSubmission


@dataclass(frozen=True)
class DiagnosticReportSummary:
    """One row of the list (everything except the log lines themselves)."""

    id: int
    report_id: str
    reason: str
    occurred_at: datetime
    received_at: datetime
    sender_user_id: int
    sender_name: str
    app_name: str
    app_version: str
    app_build_number: str | None
    device_platform: str
    comment: str | None
    log_count: int


__all__ = [
    "AppBuild",
    "DeviceProfile",
    "DiagnosticReport",
    "DiagnosticReportSummary",
    "DiagnosticSubmission",
    "LogLine",
    "ReportReason",
]
