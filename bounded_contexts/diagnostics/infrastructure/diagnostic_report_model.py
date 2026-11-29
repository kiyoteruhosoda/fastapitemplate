"""SQLAlchemy model of the diagnostics context (ADR-0109)."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from bounded_contexts.diagnostics.domain import limits
from shared.infrastructure.models.base import BigIntPk
from shared.infrastructure.models.tenancy import Tenancy, declared
from shared.kernel.database.db import Base


class DiagnosticReportModel(Base):
    """One report sent by an app. The log lines are kept as sent, as one JSON array (never searched one by one)."""

    __tablename__ = "diagnostic_reports"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "report_id", name="uq_diagnostic_reports_tenant_report"),
        declared(Tenancy.TENANT),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(BigIntPk, sa.ForeignKey("tenants.id"), nullable=False, index=True)
    #: Made by the app (UUID). A resend with the same value stores nothing new
    report_id: Mapped[str] = mapped_column(sa.String(limits.REPORT_ID_LENGTH), nullable=False)
    #: Deleting the sender deletes their reports too (they hold that person's logs)
    sender_user_id: Mapped[int] = mapped_column(
        BigIntPk, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    #: ``ReportReason`` (manual / crash / error)
    reason: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    comment: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(), nullable=False)
    received_at: Mapped[datetime] = mapped_column(sa.DateTime(), nullable=False, index=True)
    app_name: Mapped[str] = mapped_column(sa.String(limits.APP_NAME_MAX_LENGTH), nullable=False)
    app_version: Mapped[str] = mapped_column(sa.String(limits.APP_VERSION_MAX_LENGTH), nullable=False)
    app_build_number: Mapped[str | None] = mapped_column(sa.String(limits.APP_BUILD_NUMBER_MAX_LENGTH), nullable=True)
    app_git_commit: Mapped[str | None] = mapped_column(sa.String(limits.APP_GIT_COMMIT_MAX_LENGTH), nullable=True)
    app_build_date: Mapped[str | None] = mapped_column(sa.String(limits.APP_BUILD_DATE_MAX_LENGTH), nullable=True)
    flutter_version: Mapped[str | None] = mapped_column(sa.String(limits.APP_TOOLCHAIN_MAX_LENGTH), nullable=True)
    dart_version: Mapped[str | None] = mapped_column(sa.String(limits.APP_TOOLCHAIN_MAX_LENGTH), nullable=True)
    app_is_debug: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    device_platform: Mapped[str] = mapped_column(sa.String(limits.DEVICE_PLATFORM_MAX_LENGTH), nullable=False)
    device_os_version: Mapped[str | None] = mapped_column(sa.String(limits.DEVICE_OS_VERSION_MAX_LENGTH), nullable=True)
    device_model: Mapped[str | None] = mapped_column(sa.String(limits.DEVICE_MODEL_MAX_LENGTH), nullable=True)
    device_locale: Mapped[str | None] = mapped_column(sa.String(limits.DEVICE_LOCALE_MAX_LENGTH), nullable=True)
    device_time_zone: Mapped[str | None] = mapped_column(sa.String(limits.DEVICE_TIME_ZONE_MAX_LENGTH), nullable=True)
    installation_id: Mapped[str | None] = mapped_column(sa.String(limits.INSTALLATION_ID_MAX_LENGTH), nullable=True)
    #: Number of log lines (so the list need not read ``logs``)
    log_count: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    #: ``[{"timestamp", "level", "message", "error", "stack_trace"}, ...]`` (timestamps as ISO strings ending in ``Z``)
    logs: Mapped[list[dict[str, str | None]]] = mapped_column(sa.JSON(), nullable=False)


__all__ = ["DiagnosticReportModel"]
