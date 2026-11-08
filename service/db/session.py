"""
Database engine and session handling.

ONE DESIGN RULE: a database failure must never fail a query. The answer is the
product; the log row is telemetry. So every write goes through
`optional_session`, which swallows and reports failures, and the read paths
(admin endpoints) are allowed to fail loudly because an operator asking for
logs should be told the log store is down rather than shown an empty list.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..core.config import Settings
from ..core.logging import get_logger
from .models import Base

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def init_engine(settings: Settings) -> Engine:
    """Create the engine and the schema. Called from lifespan."""
    global _engine, _session_factory

    kwargs: dict[str, Any] = {"echo": settings.db_echo, "future": True}
    if settings.is_sqlite:
        path = settings.sqlite_path()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
        # SQLite is for local development only (Settings refuses it in
        # production). `check_same_thread=False` is required because the
        # bounded executor runs pipeline work - and therefore any logging it
        # triggers - on worker threads.
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 10}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = max(settings.db_pool_size, 5)
        kwargs["pool_pre_ping"] = True

    engine = create_engine(settings.database_url, **kwargs)

    if settings.is_sqlite:

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(connection: Any, _record: Any) -> None:
            cursor = connection.cursor()
            # WAL so a reader (the admin page) is not blocked by the writer
            # (every query). Without it, SQLite's single-writer lock turns
            # concurrent request logging into contention.
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    Base.metadata.create_all(engine)

    _engine = engine
    _session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    logger.info(
        "database_ready",
        extra={"backend": "sqlite" if settings.is_sqlite else "postgresql"},
    )
    return engine


def get_engine() -> Engine | None:
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    """A transactional session. Raises on failure - for read paths."""
    if _session_factory is None:
        raise RuntimeError("database is not initialised")
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def optional_session() -> Iterator[Session | None]:
    """A session that yields None and swallows failures - for write paths.

    This is the mechanism behind "a database failure never fails a query".
    The caller writes its row inside the block and does not handle database
    errors; if the store is unavailable the block receives None and skips, and
    one warning is logged.

    Deliberately NOT used for admin reads: an operator asking for the query log
    should be told the store is down, not shown an empty table that looks like
    "no queries yet".
    """
    if _session_factory is None:
        yield None
        return
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.warning(
            "database_write_failed",
            extra={"detail": type(exc).__name__},
        )
    finally:
        session.close()


def dispose() -> None:
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
