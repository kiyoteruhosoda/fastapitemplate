from abc import ABC, abstractmethod
from datetime import datetime

from bounded_contexts.diagnostics.domain.entities.diagnostic_report import (
    DiagnosticReport,
    DiagnosticReportSummary,
    DiagnosticSubmission,
)
from shared.domain.page import Page, PageRequest


class IDiagnosticReportRepository(ABC):
    """Store of diagnostic reports. The implementation takes the tenant in its constructor (ADR-0079 §2)."""

    @abstractmethod
    def add_unless_present(self, sender_user_id: int, submission: DiagnosticSubmission, received_at: datetime) -> bool:
        """Store it unless a report with the same ``report_id`` exists. ``True`` when it was stored now.

        ⚠ Must be one "insert unless duplicate" statement: check-then-insert lets both copies of a
        resend arriving at the same moment through.
        """

    @abstractmethod
    def find_newest(self, page: PageRequest) -> Page[DiagnosticReportSummary]:
        """Newest first (the admin screen)."""

    @abstractmethod
    def find_received_since(self, since: datetime | None, page: PageRequest) -> Page[DiagnosticReportSummary]:
        """Oldest first, received at or after *since* (machines reading what is new)."""

    @abstractmethod
    def get(self, report_id: int) -> DiagnosticReport | None: ...

    @abstractmethod
    def remove(self, report_id: int) -> bool:
        """``True`` when it existed (in this tenant) and was deleted."""


class IExpiredDiagnosticsRemover(ABC):
    """Deletes reports past the retention period, **across all tenants** (the periodic cleanup)."""

    @abstractmethod
    def delete_received_before(self, cutoff: datetime) -> int:
        """Delete reports received before *cutoff* and return how many were deleted."""
