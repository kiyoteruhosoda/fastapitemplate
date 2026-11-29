"""Deletion of diagnostic reports past the retention period (all tenants; ADR-0109).

The same shape as the log cleanup (``SqlExpiredLogRemover``, ADR-0075 §3): its own short-lived
connections (the caller is a resident thread outside requests), and small batches by primary key so
that the first cleanup of a large backlog never holds one long transaction or the SQLite write lock.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa

from bounded_contexts.diagnostics.domain.repositories.diagnostic_report_repository import (
    IExpiredDiagnosticsRemover,
)
from bounded_contexts.diagnostics.infrastructure.diagnostic_report_model import DiagnosticReportModel
from shared.kernel.database.db import get_engine

#: Reports can be about 1 MiB each, so the batches are smaller than the log cleanup's
DEFAULT_CHUNK_SIZE = 200


class SqlExpiredDiagnosticsRemover(IExpiredDiagnosticsRemover):
    def __init__(self, chunk_size: int = DEFAULT_CHUNK_SIZE) -> None:
        self._chunk_size = chunk_size

    def delete_received_before(self, cutoff: datetime) -> int:
        """Return the number of rows **actually deleted** (another worker may have deleted some first).

        Whether to continue is decided by the number selected, not deleted: a batch another worker
        got to first deletes 0 rows but does not mean nothing is left.
        """
        expired = (
            sa.select(DiagnosticReportModel.id)
            .where(DiagnosticReportModel.received_at < cutoff)
            .order_by(DiagnosticReportModel.id)
            .limit(self._chunk_size)
        )
        deleted = 0
        while True:
            with get_engine().begin() as connection:
                ids = list(connection.scalars(expired))
                if ids:
                    statement = sa.delete(DiagnosticReportModel).where(DiagnosticReportModel.id.in_(ids))
                    deleted += connection.execute(statement).rowcount
            if len(ids) < self._chunk_size:
                return deleted


__all__ = ["DEFAULT_CHUNK_SIZE", "SqlExpiredDiagnosticsRemover"]
