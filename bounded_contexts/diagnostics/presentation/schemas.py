"""Request and response schemas of the diagnostics context (ADR-0109).

The request is the contract with the apps (task #1141): field names, ``reason`` values and the limits
(``limits.MAX_LOG_LINES`` lines -> 422 when over; the 1 MiB body is checked before parsing -> 413).
Unknown fields are ignored, so an app may send more than the server knows. Long strings are cut
(not refused) by the use case.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from bounded_contexts.diagnostics.application.dto.report_input import (
    AppInput,
    DeviceInput,
    LogLineInput,
    ReportInput,
)
from bounded_contexts.diagnostics.domain.entities.diagnostic_report import (
    DiagnosticReport,
    DiagnosticReportSummary,
    LogLine,
    ReportReason,
)
from bounded_contexts.diagnostics.domain.limits import MAX_LOG_LINES
from presentation.fastapi.schemas.pagination import PageQueryRequest
from presentation.fastapi.schemas.types import UtcDatetime
from shared.kernel.timestamps import to_naive_utc


def _utc(value: datetime) -> datetime:
    """Received times as naive UTC (a time without an offset is taken to be UTC already)."""
    return to_naive_utc(value) or value


class AppBuildRequest(BaseModel):
    name: str
    version: str
    build_number: str | None = None
    git_commit: str | None = None
    build_date: str | None = None
    flutter_version: str | None = None
    dart_version: str | None = None
    is_debug: bool = False

    def to_input(self) -> AppInput:
        return AppInput(
            name=self.name,
            version=self.version,
            build_number=self.build_number,
            git_commit=self.git_commit,
            build_date=self.build_date,
            flutter_version=self.flutter_version,
            dart_version=self.dart_version,
            is_debug=self.is_debug,
        )


class DeviceProfileRequest(BaseModel):
    platform: str
    os_version: str | None = None
    model: str | None = None
    locale: str | None = None
    time_zone: str | None = None

    def to_input(self) -> DeviceInput:
        return DeviceInput(
            platform=self.platform,
            os_version=self.os_version,
            model=self.model,
            locale=self.locale,
            time_zone=self.time_zone,
        )


class LogLineRequest(BaseModel):
    timestamp: datetime
    #: ``verbose`` / ``debug`` / ``info`` / ``warning`` / ``error`` (kept as sent)
    level: str
    message: str
    error: str | None = None
    stack_trace: str | None = None

    def to_input(self) -> LogLineInput:
        return LogLineInput(
            timestamp=_utc(self.timestamp),
            level=self.level,
            message=self.message,
            error=self.error,
            stack_trace=self.stack_trace,
        )


class DiagnosticReportRequest(BaseModel):
    #: Made by the app (UUID v4). A resend with the same value is 204 and stores nothing new
    report_id: UUID
    reason: ReportReason
    #: What the person was doing (up to 2000 characters; longer is cut)
    comment: str | None = None
    occurred_at: datetime
    app: AppBuildRequest
    device: DeviceProfileRequest
    installation_id: str | None = None
    logs: list[LogLineRequest] = Field(default_factory=list, max_length=MAX_LOG_LINES)

    def to_input(self) -> ReportInput:
        return ReportInput(
            report_id=str(self.report_id),
            reason=self.reason.value,
            comment=self.comment,
            occurred_at=_utc(self.occurred_at),
            app=self.app.to_input(),
            device=self.device.to_input(),
            installation_id=self.installation_id,
            logs=tuple(line.to_input() for line in self.logs),
        )


class DiagnosticReportSinceRequest(PageQueryRequest):
    """Machines read what is new: reports received at or after ``since``, oldest first."""

    since: datetime | None = None


class DiagnosticReportSummaryResponse(BaseModel):
    id: int
    report_id: str
    reason: str
    occurred_at: UtcDatetime
    received_at: UtcDatetime
    sender_user_id: int
    sender_name: str
    app_name: str
    app_version: str
    app_build_number: str | None
    device_platform: str
    comment: str | None
    log_count: int

    @classmethod
    def of(cls, summary: DiagnosticReportSummary) -> DiagnosticReportSummaryResponse:
        return cls(
            id=summary.id,
            report_id=summary.report_id,
            reason=summary.reason,
            occurred_at=summary.occurred_at,
            received_at=summary.received_at,
            sender_user_id=summary.sender_user_id,
            sender_name=summary.sender_name,
            app_name=summary.app_name,
            app_version=summary.app_version,
            app_build_number=summary.app_build_number,
            device_platform=summary.device_platform,
            comment=summary.comment,
            log_count=summary.log_count,
        )


class AppBuildResponse(BaseModel):
    name: str
    version: str
    build_number: str | None
    git_commit: str | None
    build_date: str | None
    flutter_version: str | None
    dart_version: str | None
    is_debug: bool


class DeviceProfileResponse(BaseModel):
    platform: str
    os_version: str | None
    model: str | None
    locale: str | None
    time_zone: str | None


class LogLineResponse(BaseModel):
    timestamp: UtcDatetime
    level: str
    message: str
    error: str | None
    stack_trace: str | None

    @classmethod
    def of(cls, line: LogLine) -> LogLineResponse:
        return cls(
            timestamp=line.timestamp,
            level=line.level,
            message=line.message,
            error=line.error,
            stack_trace=line.stack_trace,
        )


class DiagnosticReportResponse(BaseModel):
    id: int
    report_id: str
    reason: str
    comment: str | None
    occurred_at: UtcDatetime
    received_at: UtcDatetime
    sender_user_id: int
    sender_name: str
    app: AppBuildResponse
    device: DeviceProfileResponse
    installation_id: str | None
    #: Oldest first, as the app sent them
    logs: list[LogLineResponse]

    @classmethod
    def of(cls, report: DiagnosticReport) -> DiagnosticReportResponse:
        submission = report.submission
        app, device = submission.app, submission.device
        return cls(
            id=report.id,
            report_id=submission.report_id,
            reason=submission.reason.value,
            comment=submission.comment,
            occurred_at=submission.occurred_at,
            received_at=report.received_at,
            sender_user_id=report.sender_user_id,
            sender_name=report.sender_name,
            app=AppBuildResponse(
                name=app.name,
                version=app.version,
                build_number=app.build_number,
                git_commit=app.git_commit,
                build_date=app.build_date,
                flutter_version=app.flutter_version,
                dart_version=app.dart_version,
                is_debug=app.is_debug,
            ),
            device=DeviceProfileResponse(
                platform=device.platform,
                os_version=device.os_version,
                model=device.model,
                locale=device.locale,
                time_zone=device.time_zone,
            ),
            installation_id=submission.installation_id,
            logs=[LogLineResponse.of(line) for line in submission.logs],
        )


__all__ = [
    "DiagnosticReportRequest",
    "DiagnosticReportResponse",
    "DiagnosticReportSinceRequest",
    "DiagnosticReportSummaryResponse",
]
