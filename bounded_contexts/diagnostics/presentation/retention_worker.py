"""Periodic cleanup of diagnostic reports past ``DIAGNOSTICS_RETENTION_DAYS`` (ADR-0109).

Wiring of the use case and the deletion (Infrastructure cannot import Application, so the
outermost layer assembles them). The setting is read on every round, so a change on the admin
screen takes effect from the next round without a restart.
"""

from __future__ import annotations

from bounded_contexts.diagnostics.application.use_cases.purge_expired_diagnostics import PurgeExpiredDiagnostics
from bounded_contexts.diagnostics.domain.value_objects.retention import DiagnosticsRetention
from bounded_contexts.diagnostics.infrastructure.sql_expired_diagnostics_remover import (
    SqlExpiredDiagnosticsRemover,
)
from shared.kernel.scheduling import start_interval_worker
from shared.kernel.timestamps import utcnow

WORKER_NAME = "diagnostics-retention"

# Retention is in days, so a few checks a day are enough (the same interval as the log cleanup).
PURGE_INTERVAL_SECONDS = 6 * 60 * 60


def purge_expired_diagnostics_once() -> None:
    """Run one cleanup with the current setting."""
    from shared.kernel.settings.settings import settings

    retention = DiagnosticsRetention(days=settings.diagnostics_retention_days)
    PurgeExpiredDiagnostics(SqlExpiredDiagnosticsRemover()).execute(retention, utcnow())


def start_diagnostics_retention_worker() -> None:
    """Start the periodic cleanup (call from the process's startup)."""
    start_interval_worker(WORKER_NAME, purge_expired_diagnostics_once, PURGE_INTERVAL_SECONDS)


__all__ = [
    "PURGE_INTERVAL_SECONDS",
    "WORKER_NAME",
    "purge_expired_diagnostics_once",
    "start_diagnostics_retention_worker",
]
