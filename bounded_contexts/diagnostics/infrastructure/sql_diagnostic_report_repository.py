"""SQLAlchemy implementation of ``IDiagnosticReportRepository``. Takes the tenant in the constructor (ADR-0079 §2).

⚠ **A resend is absorbed by one "insert unless duplicate" INSERT** (the same as
``SqlDpopProofReplayRepository``). Check-then-insert lets both copies arriving at once through, and
catching the unique violation would roll back the request's transaction too.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects import mysql, sqlite
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import Insert

from bounded_contexts.diagnostics.domain.entities.diagnostic_report import (
    AppBuild,
    DeviceProfile,
    DiagnosticReport,
    DiagnosticReportSummary,
    DiagnosticSubmission,
    LogLine,
    ReportReason,
)
from bounded_contexts.diagnostics.domain.repositories.diagnostic_report_repository import (
    IDiagnosticReportRepository,
)
from bounded_contexts.diagnostics.infrastructure.diagnostic_report_model import DiagnosticReportModel
from shared.domain.page import Page, PageRequest
from shared.infrastructure.models import User
from shared.kernel.timestamps import isoformat_utc, to_naive_utc

_Model = DiagnosticReportModel

#: Columns the list reads (everything except ``logs``, which can be about 1 MiB per row)
_SUMMARY_COLUMNS = (
    _Model.id,
    _Model.report_id,
    _Model.reason,
    _Model.occurred_at,
    _Model.received_at,
    _Model.sender_user_id,
    User.username,
    _Model.app_name,
    _Model.app_version,
    _Model.app_build_number,
    _Model.device_platform,
    _Model.comment,
    _Model.log_count,
)


class SqlDiagnosticReportRepository(IDiagnosticReportRepository):
    def __init__(self, session: Session, tenant_id: int) -> None:
        self._session = session
        self._tenant_id = tenant_id

    def add_unless_present(self, sender_user_id: int, submission: DiagnosticSubmission, received_at: datetime) -> bool:
        values = {
            "tenant_id": self._tenant_id,
            "sender_user_id": sender_user_id,
            "received_at": received_at,
            **_submission_columns(submission),
        }
        result = cast(CursorResult[Any], self._session.execute(self._insert_unless_present().values(**values)))
        return result.rowcount == 1

    def find_newest(self, page: PageRequest) -> Page[DiagnosticReportSummary]:
        return self._page(page, (), (_Model.received_at.desc(), _Model.id.desc()))

    def find_received_since(self, since: datetime | None, page: PageRequest) -> Page[DiagnosticReportSummary]:
        received = () if since is None else (_Model.received_at >= since,)
        return self._page(page, received, (_Model.received_at, _Model.id))

    def get(self, report_id: int) -> DiagnosticReport | None:
        found = self._session.execute(
            select(_Model, User.username)
            .join(User, User.id == _Model.sender_user_id)
            .where(_Model.id == report_id, self._owned())
        ).one_or_none()
        return None if found is None else _to_report(found[0], found[1])

    def remove(self, report_id: int) -> bool:
        result = cast(
            CursorResult[Any],
            self._session.execute(delete(_Model).where(_Model.id == report_id, self._owned())),
        )
        return result.rowcount == 1

    def _owned(self) -> ColumnElement[bool]:
        return _Model.tenant_id == self._tenant_id

    def _page(
        self,
        page: PageRequest,
        conditions: tuple[ColumnElement[bool], ...],
        order_by: tuple[Any, ...],
    ) -> Page[DiagnosticReportSummary]:
        where = (self._owned(), *conditions)
        rows = self._session.execute(
            select(*_SUMMARY_COLUMNS)
            .join(User, User.id == _Model.sender_user_id)
            .where(*where)
            .order_by(*order_by)
            .limit(page.limit)
            .offset(page.offset)
        ).all()
        total = self._session.scalar(select(func.count()).select_from(_Model).where(*where))
        return Page(entries=[_to_summary(row) for row in rows], total=total or 0)

    def _insert_unless_present(self) -> Insert:
        if self._session.get_bind().dialect.name == "sqlite":
            return sqlite.insert(_Model).on_conflict_do_nothing()
        # MariaDB / MySQL
        return mysql.insert(_Model).prefix_with("IGNORE")


def _submission_columns(submission: DiagnosticSubmission) -> dict[str, object]:
    app, device = submission.app, submission.device
    return {
        "report_id": submission.report_id,
        "reason": submission.reason.value,
        "comment": submission.comment,
        "occurred_at": to_naive_utc(submission.occurred_at),
        "app_name": app.name,
        "app_version": app.version,
        "app_build_number": app.build_number,
        "app_git_commit": app.git_commit,
        "app_build_date": app.build_date,
        "flutter_version": app.flutter_version,
        "dart_version": app.dart_version,
        "app_is_debug": app.is_debug,
        "device_platform": device.platform,
        "device_os_version": device.os_version,
        "device_model": device.model,
        "device_locale": device.locale,
        "device_time_zone": device.time_zone,
        "installation_id": submission.installation_id,
        "log_count": len(submission.logs),
        "logs": [_log_json(line) for line in submission.logs],
    }


def _log_json(line: LogLine) -> dict[str, str | None]:
    return {
        "timestamp": isoformat_utc(line.timestamp),
        "level": line.level,
        "message": line.message,
        "error": line.error,
        "stack_trace": line.stack_trace,
    }


def _log_line(raw: dict[str, str | None]) -> LogLine:
    timestamp = raw.get("timestamp") or ""
    return LogLine(
        timestamp=to_naive_utc(datetime.fromisoformat(timestamp)) or datetime.min,
        level=raw.get("level") or "",
        message=raw.get("message") or "",
        error=raw.get("error"),
        stack_trace=raw.get("stack_trace"),
    )


def _to_summary(row: Sequence[Any]) -> DiagnosticReportSummary:
    """One row of ``_SUMMARY_COLUMNS`` (same order)."""
    (
        report_key,
        report_id,
        reason,
        occurred_at,
        received_at,
        sender_user_id,
        sender_name,
        app_name,
        app_version,
        app_build_number,
        device_platform,
        comment,
        log_count,
    ) = row
    return DiagnosticReportSummary(
        id=report_key,
        report_id=report_id,
        reason=reason,
        occurred_at=occurred_at,
        received_at=received_at,
        sender_user_id=sender_user_id,
        sender_name=sender_name,
        app_name=app_name,
        app_version=app_version,
        app_build_number=app_build_number,
        device_platform=device_platform,
        comment=comment,
        log_count=log_count,
    )


def _to_report(row: DiagnosticReportModel, sender_name: str) -> DiagnosticReport:
    return DiagnosticReport(
        id=row.id,
        sender_user_id=row.sender_user_id,
        sender_name=sender_name,
        received_at=row.received_at,
        submission=DiagnosticSubmission(
            report_id=row.report_id,
            reason=ReportReason(row.reason),
            occurred_at=row.occurred_at,
            app=AppBuild(
                name=row.app_name,
                version=row.app_version,
                build_number=row.app_build_number,
                git_commit=row.app_git_commit,
                build_date=row.app_build_date,
                flutter_version=row.flutter_version,
                dart_version=row.dart_version,
                is_debug=row.app_is_debug,
            ),
            device=DeviceProfile(
                platform=row.device_platform,
                os_version=row.device_os_version,
                model=row.device_model,
                locale=row.device_locale,
                time_zone=row.device_time_zone,
            ),
            logs=tuple(_log_line(raw) for raw in row.logs),
            comment=row.comment,
            installation_id=row.installation_id,
        ),
    )


__all__ = ["SqlDiagnosticReportRepository"]
