"""SQLAlchemy foundation (DeclarativeBase and engine management).

Models inherit from :class:`Base`. The engine is created lazily from ``settings.database_uri``,
and tests replace it with in-memory SQLite via :func:`set_engine`.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Base class of all SQLAlchemy models."""


_engine: sa.Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> sa.Engine:
    global _engine
    if _engine is None:
        from shared.kernel.settings.settings import settings

        url = settings.database_uri
        if not url:
            raise RuntimeError("DATABASE_URI is not set. Check the environment variables.")
        _engine = sa.create_engine(url, **engine_options(url))
    return _engine


def engine_options(url: str) -> dict[str, object]:
    """Options of the engine for *url*.

    ⚠ **READ COMMITTED on MariaDB / MySQL** (ADR-0113). The code takes a row lock (``FOR UPDATE``) and then
    reads what it is about to change. Under InnoDB's default REPEATABLE READ those reads come from the
    snapshot taken at the request's first query, so a write that waited for the lock checked stale rows
    (a lost update); from MariaDB 11.6 the lock itself fails with error 1020 instead. Under READ COMMITTED
    every statement sees what is committed, which is what "lock, then check" needs.
    """
    if url.startswith("sqlite"):
        return {}
    return {"pool_pre_ping": True, "pool_recycle": 3600, "isolation_level": "READ COMMITTED"}


def set_engine(engine: sa.Engine | None) -> None:
    """Replace the engine (for tests). ``None`` resets it."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = None


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


__all__ = ["Base", "engine_options", "get_engine", "get_session_factory", "set_engine"]
