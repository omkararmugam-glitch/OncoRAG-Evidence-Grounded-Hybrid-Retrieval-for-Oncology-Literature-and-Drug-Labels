"""
SQLAlchemy 2 models: query_log, feedback, eval_run.

THREE TABLES, AND NO EMBEDDINGS. Vectors live in FAISS, which is the right
store for them and is mounted read-only. Putting them in Postgres as well
would double the storage, add a second thing that can disagree with the index,
and gain nothing - Postgres is not doing the nearest-neighbour search.

THE PRIVACY DEFAULT IS IN THE SCHEMA, not only in the code that writes it:
`question_hash` is NOT NULL and `question_text` is nullable. A row without
text is the normal case, and the column being nullable is what makes that
representable rather than requiring an empty string that looks like a bug.
See docs/adr/0004-log-privacy.md.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base.

    `JSON` rather than `JSONB` because the same schema has to run on SQLite
    for local development. The columns holding JSON are small lists of tier
    names, so the loss of JSONB indexing costs nothing here.
    """


class QueryLog(Base):
    """One row per answered query.

    Written on every `/query`, and deliberately never on the request path's
    critical section: a database failure logs a warning and increments a
    metric, and the answer is still returned. Observability must not be able
    to take down the thing it observes.
    """

    __tablename__ = "query_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # The default identity of a query. SHA-256 of the normalized question.
    question_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # NULL unless CONSOLE_LOG_QUESTION_TEXT is on, and redacted when present.
    question_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="full")
    refused_by: Mapped[str] = mapped_column(String(10), nullable=False, default="none")
    gate_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    sections_included: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    citation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_citation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    disclaimers_added_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    retrieval_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    generation_ms: Mapped[float | None] = mapped_column(Float, nullable=True)

    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    index_version: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    __table_args__ = (
        # Supports "what is asked most often" without scanning: the admin
        # aggregate groups by hash within a time window.
        Index("ix_query_log_hash_created", "question_hash", "created_at"),
        # Supports the retention job, which deletes by age.
        Index("ix_query_log_created_only", "created_at"),
    )


class Feedback(Base):
    """A rating against a specific answer, identified by request_id.

    Keyed on request_id rather than the question so that submitting feedback
    does not require the client to send the question text a second time -
    which would re-expose exactly the text the privacy default exists to avoid
    storing.
    """

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # Always redacted before storage - a comment box invites "call me on ...".
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    index_version: Mapped[str | None] = mapped_column(String(32), nullable=True)


class EvalRun(Base):
    """A recorded evaluation run.

    The evaluation RESULTS are files produced by the evaluation scripts; this
    table is the registry of which runs exist, with the configuration snapshot
    and corpus identity needed to interpret them. A metric without the config
    and corpus that produced it is not reproducible, and this project has
    already had to correct figures that had drifted from the configuration they
    were measured under.
    """

    __tablename__ = "eval_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    corpus_documents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    corpus_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    corpus_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    index_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    git_commit: Mapped[str | None] = mapped_column(String(40), nullable=True)

    config_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_file: Mapped[str | None] = mapped_column(String(255), nullable=True)
