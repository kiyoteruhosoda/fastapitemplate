"""Receive a diagnostic report from an app (``POST /api/app/diagnostics``; ADR-0109).

A resend of the same ``report_id`` is accepted and stores nothing new: the app resends when it did
not see the answer (network cut, app killed), and both sends must end as "done" on the app's side.
"""

from __future__ import annotations

import logging
from datetime import datetime

from bounded_contexts.diagnostics.application.dto.report_input import AppInput, DeviceInput, ReportInput
from bounded_contexts.diagnostics.domain.entities.diagnostic_report import (
    AppBuild,
    DeviceProfile,
    DiagnosticSubmission,
    LogLine,
    ReportReason,
)
from bounded_contexts.diagnostics.domain.repositories.diagnostic_report_repository import (
    IDiagnosticReportRepository,
)

logger = logging.getLogger(__name__)


class ReceiveDiagnosticReport:
    def __init__(self, reports: IDiagnosticReportRepository) -> None:
        self._reports = reports

    def execute(self, sender_user_id: int, report: ReportInput, now: datetime) -> bool:
        """Store the report. ``False`` when it was a resend (already stored)."""
        submission = to_submission(report).clipped()
        stored = self._reports.add_unless_present(sender_user_id, submission, now)
        # No comment, log text or device details in our own log: they may carry personal information
        logger.info(
            "diagnostic_report_received" if stored else "diagnostic_report_resent",
            extra={"reason": submission.reason.value, "log_lines": len(submission.logs)},
        )
        return stored


def to_submission(report: ReportInput) -> DiagnosticSubmission:
    return DiagnosticSubmission(
        report_id=report.report_id,
        reason=ReportReason(report.reason),
        occurred_at=report.occurred_at,
        app=_app_build(report.app),
        device=_device_profile(report.device),
        logs=tuple(
            LogLine(
                timestamp=line.timestamp,
                level=line.level,
                message=line.message,
                error=line.error,
                stack_trace=line.stack_trace,
            )
            for line in report.logs
        ),
        comment=report.comment,
        installation_id=report.installation_id,
    )


def _app_build(app: AppInput) -> AppBuild:
    return AppBuild(
        name=app.name,
        version=app.version,
        build_number=app.build_number,
        git_commit=app.git_commit,
        build_date=app.build_date,
        flutter_version=app.flutter_version,
        dart_version=app.dart_version,
        is_debug=app.is_debug,
    )


def _device_profile(device: DeviceInput) -> DeviceProfile:
    return DeviceProfile(
        platform=device.platform,
        os_version=device.os_version,
        model=device.model,
        locale=device.locale,
        time_zone=device.time_zone,
    )


__all__ = ["ReceiveDiagnosticReport", "to_submission"]
