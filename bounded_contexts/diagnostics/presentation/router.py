"""diagnostics context API (quality improvement mode; ADR-0109).

============================================= ======================= ===================================
Endpoint                                      Who                     Gate
============================================= ======================= ===================================
``POST /api/app/diagnostics``                 the app (or the Web)    signed in (:data:`AppOrWebPrincipalDep`)
``GET /api/admin/diagnostics[/{id}]``         the admin screen        ``diagnostics:view``
``DELETE /api/admin/diagnostics/{id}``        the admin screen        ``diagnostics:write``
``GET /api/machine/diagnostics[/{id}]``       machines (Claude)       ``diagnostics:view`` (ADR-0087)
============================================= ======================= ===================================

Every read and write is limited to the principal's tenant. Reports of other tenants are 404.
The 1 MiB body limit of the receiving endpoint is enforced before the body is parsed
(``RequestBodyLimitMiddleware``; see ``app.py``).
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from bounded_contexts.audit.domain.entities.audit_event import AuditEventType
from bounded_contexts.audit.domain.value_objects.audit_target import AuditTarget, AuditTargetType
from bounded_contexts.audit.presentation.dependencies import AuditRecorderDep
from bounded_contexts.diagnostics.application.use_cases.diagnostic_report_book import DiagnosticReportBook
from bounded_contexts.diagnostics.application.use_cases.receive_diagnostic_report import ReceiveDiagnosticReport
from bounded_contexts.diagnostics.infrastructure.sql_diagnostic_report_repository import (
    SqlDiagnosticReportRepository,
)
from bounded_contexts.diagnostics.presentation.schemas import (
    DiagnosticReportRequest,
    DiagnosticReportResponse,
    DiagnosticReportSinceRequest,
    DiagnosticReportSummaryResponse,
)
from bounded_contexts.identity_federation.presentation.app_bearer import AppOrWebPrincipalDep
from presentation.fastapi.dependencies.auth import require_permission
from presentation.fastapi.dependencies.tenant import TENANT_REQUIRED, TenantIdDep
from presentation.fastapi.schemas.pagination import PageQueryRequest, PageResponse
from shared.kernel.database.session import get_db
from shared.kernel.timestamps import to_naive_utc, utcnow

logger = logging.getLogger(__name__)

#: Path of the receiving endpoint (the body limit is keyed by it)
DIAGNOSTICS_RECEIVE_PATH = "/api/app/diagnostics"

app_router = APIRouter(prefix=DIAGNOSTICS_RECEIVE_PATH, tags=["app"])
admin_router = APIRouter(prefix="/api/admin/diagnostics", tags=["admin"])
machine_router = APIRouter(prefix="/api/machine/diagnostics", tags=["machine"])

DbDep = Annotated[Session, Depends(get_db)]
_VIEW = [Depends(require_permission("diagnostics:view"))]
_WRITE = [Depends(require_permission("diagnostics:write"))]


def get_report_book(db: DbDep, tenant_id: TenantIdDep) -> DiagnosticReportBook:
    return DiagnosticReportBook(SqlDiagnosticReportRepository(db, tenant_id))


ReportBookDep = Annotated[DiagnosticReportBook, Depends(get_report_book)]


# --- From the app ----------------------------------------------------------------


@app_router.post("", status_code=status.HTTP_204_NO_CONTENT)
def receive_report(body: DiagnosticReportRequest, principal: AppOrWebPrincipalDep, db: DbDep) -> None:
    """Store a report from an app in the quality improvement mode. A resend of the same ``report_id`` is also 204.

    ⚠ A person outside the tenants (an operator) has nowhere to store it: 403 ``tenant_required``.
    """
    if principal.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"error": TENANT_REQUIRED})
    reports = SqlDiagnosticReportRepository(db, principal.tenant_id)
    ReceiveDiagnosticReport(reports).execute(principal.user_id, body.to_input(), utcnow())


# --- The admin screen ------------------------------------------------------------


@admin_router.get("", response_model=PageResponse[DiagnosticReportSummaryResponse], dependencies=_VIEW)
def list_reports(
    query: Annotated[PageQueryRequest, Query()], book: ReportBookDep
) -> PageResponse[DiagnosticReportSummaryResponse]:
    """Newest first."""
    page = book.newest(query.to_page())
    return PageResponse(entries=[DiagnosticReportSummaryResponse.of(s) for s in page.entries], total=page.total)


@admin_router.get("/{report_id}", response_model=DiagnosticReportResponse, dependencies=_VIEW)
def get_report(report_id: int, book: ReportBookDep) -> DiagnosticReportResponse:
    return DiagnosticReportResponse.of(book.get(report_id))


@admin_router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_WRITE)
def delete_report(report_id: int, book: ReportBookDep, audit: AuditRecorderDep) -> None:
    book.delete(report_id)
    audit.execute(
        AuditEventType.DIAGNOSTIC_REPORT_DELETED,
        target=AuditTarget.of(AuditTargetType.DIAGNOSTIC_REPORT, report_id),
    )
    logger.info("diagnostic_report_deleted", extra={"diagnostic_report_id": report_id})


# --- Machines (Claude reading reports to analyse them; ADR-0087) ------------------


@machine_router.get("", response_model=PageResponse[DiagnosticReportSummaryResponse], dependencies=_VIEW)
def list_reports_since(
    query: Annotated[DiagnosticReportSinceRequest, Query()], book: ReportBookDep
) -> PageResponse[DiagnosticReportSummaryResponse]:
    """Reports received at or after ``since``, **oldest first**.

    To read only what is new, pass the ``received_at`` of the last report already read as ``since``
    (that report comes back once more; skip it by ``id``).
    """
    page = book.received_since(to_naive_utc(query.since), query.to_page())
    return PageResponse(entries=[DiagnosticReportSummaryResponse.of(s) for s in page.entries], total=page.total)


@machine_router.get("/{report_id}", response_model=DiagnosticReportResponse, dependencies=_VIEW)
def get_report_for_machine(report_id: int, book: ReportBookDep) -> DiagnosticReportResponse:
    """The whole report, log lines included."""
    return DiagnosticReportResponse.of(book.get(report_id))


__all__ = ["DIAGNOSTICS_RECEIVE_PATH", "admin_router", "app_router", "get_report_book", "machine_router"]
