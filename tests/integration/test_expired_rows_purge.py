"""The purge of expired rows (ADR-0112): it deletes only what is past and never fails the request."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from bounded_contexts.identity_federation.infrastructure.identity_federation_models import (
    FederatedSessionRevocationRecord as Revocation,
)
from shared.kernel.database.db import Base
from shared.kernel.database.purge import purge_expired

NOW = datetime(2026, 12, 20, 9, 0, 0)


def _revocation(jti: str, expires_at: datetime) -> Revocation:
    return Revocation(jti=jti, issuer="https://idp.test", subject="s", revoked_at=NOW, expires_at=expires_at)


def _expired_before(now: datetime) -> sa.Delete:
    return delete(Revocation).where(Revocation.expires_at < now)


def _jtis(session: Session) -> list[str]:
    return sorted(session.scalars(select(Revocation.jti)))


def test_only_the_expired_rows_go(db_session: Session) -> None:
    db_session.add_all(
        [_revocation("past", NOW - timedelta(seconds=1)), _revocation("future", NOW + timedelta(seconds=1))]
    )
    db_session.flush()

    deleted = purge_expired(db_session, _expired_before(NOW))

    assert deleted == 1
    assert _jtis(db_session) == ["future"]


@pytest.fixture
def file_engine(tmp_path: Path) -> Iterator[sa.Engine]:
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'purge.db'}")
    Base.metadata.create_all(engine, tables=[Base.metadata.tables[Revocation.__tablename__]])
    yield engine
    engine.dispose()


def test_a_failed_purge_on_its_own_connection_leaves_the_request_going(
    file_engine: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    # As on MariaDB: the purge takes another connection. There SQLite refuses its first statement
    # (no innodb_lock_wait_timeout), standing in for error 1020; the request's work must survive.
    monkeypatch.setattr(file_engine.dialect, "name", "mysql")
    session = sessionmaker(bind=file_engine)()
    session.add(_revocation("request", NOW + timedelta(minutes=5)))
    session.flush()

    deleted = purge_expired(session, _expired_before(NOW))
    session.commit()

    assert deleted == 0
    assert _jtis(session) == ["request"]
    session.close()
