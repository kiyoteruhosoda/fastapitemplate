"""Reading and deleting diagnostic reports (the admin screen and the machine endpoints; ADR-0109)."""

from __future__ import annotations

from datetime import datetime

from bounded_contexts.diagnostics.domain.entities.diagnostic_report import DiagnosticReport, DiagnosticReportSummary
from bounded_contexts.diagnostics.domain.exceptions import DiagnosticReportNotFoundError
from bounded_contexts.diagnostics.domain.repositories.diagnostic_report_repository import (
    IDiagnosticReportRepository,
)
from shared.domain.page import Page, PageRequest


class DiagnosticReportBook:
    def __init__(self, reports: IDiagnosticReportRepository) -> None:
        self._reports = reports

    def newest(self, page: PageRequest) -> Page[DiagnosticReportSummary]:
        return self._reports.find_newest(page)

    def received_since(self, since: datetime | None, page: PageRequest) -> Page[DiagnosticReportSummary]:
        return self._reports.find_received_since(since, page)

    def get(self, report_id: int) -> DiagnosticReport:
        report = self._reports.get(report_id)
        if report is None:
            raise DiagnosticReportNotFoundError
        return report

    def delete(self, report_id: int) -> None:
        if not self._reports.remove(report_id):
            raise DiagnosticReportNotFoundError


__all__ = ["DiagnosticReportBook"]
