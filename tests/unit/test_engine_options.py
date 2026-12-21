"""The engine's options per database (ADR-0113)."""

from __future__ import annotations

from shared.kernel.database.db import engine_options


def test_mariadb_runs_read_committed() -> None:
    options = engine_options("mysql+pymysql://app:secret@db/app")

    # Lock-then-check needs every statement to see what is committed (ADR-0113)
    assert options["isolation_level"] == "READ COMMITTED"
    assert options["pool_pre_ping"] is True


def test_sqlite_takes_no_options() -> None:
    assert engine_options("sqlite://") == {}
