"""Best-effort purge of expired rows, outside the request's transaction.

Several tables drop their expired rows whenever a new row is written (there is no periodic job),
for example WebAuthn challenges, SSO login tickets and session revocations.

⚠ **Not in the request's transaction on MariaDB.** From MariaDB 11.6 ``innodb_snapshot_isolation``
is on by default. A REPEATABLE READ transaction that has read anything, then deletes a row another
transaction deleted after that read, fails with error 1020 ("Record has changed since last read")
and **the whole transaction is rolled back** (a savepoint does not survive it). Two requests at
once both purging the same expired rows made one of them a 500 (2026-12-19, lockbox-stg on
MariaDB 13).

So the purge runs in its own short transaction on another connection, and any failure only skips
it: the next write purges again. A short lock wait keeps it from waiting on a lock the request's
own transaction holds (ADR-0112).

SQLite (the tests) keeps the purge in the request's session: it has no such conflict, and its one
connection (``StaticPool``) would make a second "connection" commit the request's writes.
"""

from __future__ import annotations

import logging
from typing import Any, cast

from sqlalchemy import Connection, CursorResult, Delete, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

#: Seconds the purge waits for a row lock before it gives up (the request does not wait on it).
_LOCK_WAIT_SECONDS = 1


def purge_expired(session: Session, statement: Delete) -> int:
    """Run *statement*, a ``DELETE`` of expired rows, as a best-effort purge (ADR-0112).

    Returns the number of rows deleted (0 when the purge was skipped). Never fails the caller on
    MariaDB / MySQL.
    """
    bind = session.get_bind()
    if bind.dialect.name == "sqlite":
        return _rowcount(session.execute(statement))
    try:
        with bind.engine.connect() as connection:
            return _purge_on(connection, statement)
    except DBAPIError as error:
        logger.info("expired_rows_purge_skipped", extra={"table": str(statement.table), "error": type(error).__name__})
        return 0


def _purge_on(connection: Connection, statement: Delete) -> int:
    """Run *statement* in a transaction of its own; the lock wait goes back to the default for the pool."""
    connection.execute(text(f"SET SESSION innodb_lock_wait_timeout = {_LOCK_WAIT_SECONDS}"))
    try:
        deleted = _rowcount(connection.execute(statement))
        connection.commit()
        return deleted
    finally:
        connection.rollback()
        connection.execute(text("SET SESSION innodb_lock_wait_timeout = DEFAULT"))
        connection.commit()


def _rowcount(result: object) -> int:
    return int(cast("CursorResult[Any]", result).rowcount or 0)


__all__ = ["purge_expired"]
