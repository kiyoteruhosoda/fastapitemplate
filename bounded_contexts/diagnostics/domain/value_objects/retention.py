"""How long diagnostic reports are kept (``DIAGNOSTICS_RETENTION_DAYS``; ADR-0109).

Unlike the logs (ADR-0075 §3, kept forever by default), reports default to 30 days: they hold the
person's recent logs, and they are only useful while the build they came from is current.
``0`` or less means "never delete" (a typo in the setting must not delete even the newest reports).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

KEEP_FOREVER = 0


@dataclass(frozen=True, slots=True)
class DiagnosticsRetention:
    days: int

    def cutoff(self, now: datetime) -> datetime | None:
        """Reports received before this are deleted. ``None`` when set to never delete."""
        if self.days <= KEEP_FOREVER:
            return None
        return now - timedelta(days=self.days)


__all__ = ["KEEP_FOREVER", "DiagnosticsRetention"]
