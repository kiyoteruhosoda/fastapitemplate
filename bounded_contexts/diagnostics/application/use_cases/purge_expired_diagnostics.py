"""Delete diagnostic reports past the retention period (called from the periodic worker; ADR-0109).

The number deleted goes to the application log, so operators can see on the admin screen that the
cleanup works. Rounds that delete nothing write nothing.
"""

from __future__ import annotations

import logging
from datetime import datetime

from bounded_contexts.diagnostics.domain.repositories.diagnostic_report_repository import (
    IExpiredDiagnosticsRemover,
)
from bounded_contexts.diagnostics.domain.value_objects.retention import DiagnosticsRetention

logger = logging.getLogger(__name__)


class PurgeExpiredDiagnostics:
    def __init__(self, remover: IExpiredDiagnosticsRemover) -> None:
        self._remover = remover

    def execute(self, retention: DiagnosticsRetention, now: datetime) -> int:
        cutoff = retention.cutoff(now)
        if cutoff is None:
            return 0
        deleted = self._remover.delete_received_before(cutoff)
        if deleted:
            logger.info(
                "Deleted diagnostic reports past their retention period",
                extra={"event": "diagnostics.retention.purged", "deleted_reports": deleted},
            )
        return deleted


__all__ = ["PurgeExpiredDiagnostics"]
