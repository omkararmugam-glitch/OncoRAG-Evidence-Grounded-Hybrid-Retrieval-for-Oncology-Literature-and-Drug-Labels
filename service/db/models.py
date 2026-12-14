"""
SQLAlchemy 2 models. Two groups of tables, with different jobs.

TELEMETRY, written by the service: `query_log`, `feedback`, `eval_run`.
CORPUS PROJECTION, written by a loader script: `document`, `chunk`,
`index_version`, `fetch_run`.

THE PROJECTION IS A PROJECTION. The markdown files under `data/documents/` are
the source of truth and the FAISS index plus `chunk_metadata.json` are what
retrieval reads. Nothing in `src/` queries Postgres - the pipeline cannot, by
construction, because it does not import this package. These tables exist so
the API and the dashboard can paginate, filter and search 4,000+ documents
with a database doing the work instead of a Python list comprehension over a
200 MB JSON file held in the web process.

The whole projection is rebuildable from the files by
`scripts/load_corpus_to_db.py`, which is the property that makes it safe to
treat as disposable: if it is wrong, delete it and reload.

NO EMBEDDINGS, AND NO RAW DOCUMENT TEXT. Vectors live in FAISS, which is the
right store for them. `chunk.text` IS here, because the dashboard shows the
passage a citation points at and fetching that from a 221 MB JSON file per
request is the thing this table exists to avoid - but the full markdown
document is not, and `document.file_path` points at the file instead.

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
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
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


# ==========================================================================
# Corpus projection
# ==========================================================================
class Document(Base):
    """One markdown file in the corpus.

    KEYED ON `content_hash`, not on the path. That is what makes the loader
    idempotent: re-running it over an unchanged corpus updates nothing,
    because the hash is the identity. A document whose text changes gets a new
    hash and is updated in place; a document that is deleted from disk is
    reported by the loader rather than silently left behind, because a
    projection that quietly retains removed documents is worse than one that
    is obviously stale.

    `first_indexed_version` records the index version this document was first
    seen in, which is how the dashboard can say "added in this rebuild"
    without diffing two manifests.
    """

    __tablename__ = "document"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    tier: Mapped[str] = mapped_column(String(40), nullable=False)
    cancer_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The file, not its contents. The files are the source of truth and this
    # column is the pointer back to them.
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_indexed_version: Mapped[str | None] = mapped_column(String(32), nullable=True)

    __table_args__ = (
        # The three facets the Corpus page filters on. Separate single-column
        # indexes rather than one composite: the page lets a reader combine
        # them in any order, so a composite on (tier, cancer_type, license)
        # would only help queries that constrain tier.
        Index("ix_document_tier", "tier"),
        Index("ix_document_cancer_type", "cancer_type"),
        Index("ix_document_license", "license"),
        # Supports the default listing order without a sort.
        Index("ix_document_tier_id", "tier", "id"),
    )


class Chunk(Base):
    """One chunk, per index version.

    THE PRIMARY KEY IS (index_version, chunk_id), which is the whole point of
    this table's shape: two index versions can be present at once, which is
    what makes an index swap safe to stage. The loader writes the new
    version's rows, verifies them against the FAISS index, and only then marks
    the version active. Until that moment the old version is still the active
    one and the dashboard still reads it.

    `faiss_position` is the integer FAISS returns from a search. It is stored
    so the projection can be VERIFIED against the index rather than trusted:
    `load_corpus_to_db.py` refuses to activate a version whose positions do
    not line up, because a projection that is off by one maps every citation
    to the wrong passage while looking entirely healthy.
    """

    __tablename__ = "chunk"

    index_version: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("index_version.version", ondelete="CASCADE"),
        primary_key=True,
    )
    chunk_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    document_id: Mapped[str] = mapped_column(String(255), nullable=False)
    faiss_position: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str] = mapped_column(Text, nullable=False, default="")
    section_role: Mapped[str] = mapped_column(String(60), nullable=False, default="generic")
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # The passage itself. Present because the dashboard shows the text a
    # citation points at; the full markdown document is not here.
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (
        Index("ix_chunk_version_document", "index_version", "document_id"),
        # Position lookups are how a retrieval result is resolved back to a
        # chunk row, and how the alignment check walks the index.
        Index("ix_chunk_version_position", "index_version", "faiss_position"),
        UniqueConstraint("index_version", "faiss_position", name="uq_chunk_version_position"),
    )


class IndexVersion(Base):
    """One built index, and whether it is the one being served.

    `is_active` is a single-row-true invariant enforced by the loader rather
    than by the schema, because expressing it in portable DDL costs more than
    it is worth here: a partial unique index works on Postgres and not on
    SQLite, and the loader is the only writer. `active_version()` reads the
    most recent active row, so a stray second active row degrades to "the
    newest one wins" rather than to an error.
    """

    __tablename__ = "index_version"

    version: Mapped[str] = mapped_column(String(32), primary_key=True)
    built_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    git_commit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    corpus_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    doc_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # What the alignment check found, kept so an operator can see WHY a
    # version was or was not activated without re-running the loader.
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # The corpus statistics payload, COMPUTED ONCE BY THE LOADER.
    #
    # Not computed per request, and not derived in SQL. Counting chunks per
    # tier means joining 85,153 chunk rows to document, which measured at
    # 51 ms in the database and ~68 ms end to end - the slowest query on the
    # Corpus page by a factor of seven, for a figure that cannot change once
    # the version is built.
    #
    # Storing a derived value normally invites the two copies to disagree.
    # Here they cannot: the row is keyed by the index version, the loader is
    # its only writer, and a new build gets a new version and a new row. The
    # value is immutable for the life of the key.
    statistics: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (Index("ix_index_version_active", "is_active", "built_at"),)


class FetchRun(Base):
    """One run of one corpus fetcher.

    Written from the fetch manifests by the loader, not by the fetchers
    themselves: the fetchers write files, and this table is part of the
    projection like everything else here. It answers "when did this tier last
    change and how much of it failed", which the manifests also answer but
    only by reading ten JSON files.
    """

    __tablename__ = "fetch_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tier: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint("tier", "source", "finished_at", name="uq_fetch_run_identity"),
    )


# --------------------------------------------------------------------------
# Full-text search on the title, Postgres only.
#
# FOR THE DASHBOARD'S TITLE BOX AND NOTHING ELSE. Retrieval is BM25 plus a
# dense index plus a cross-encoder, measured and reported; a Postgres tsvector
# is none of those and must never be wired into it. The brief is explicit, and
# so is this comment, because "we already have full-text search in Postgres"
# is exactly the shortcut someone takes later.
#
# Created in the Alembic migration rather than here: a GIN index over
# `to_tsvector(...)` is a Postgres expression index, SQLite has neither GIN nor
# tsvector, and `Base.metadata.create_all()` runs against both. The migration
# guards on the dialect; `corpus_db.py` falls back to a LIKE scan when the
# index is absent, so local SQLite development works with the same code.
# --------------------------------------------------------------------------
TITLE_SEARCH_INDEX_NAME = "ix_document_title_gin"
TITLE_SEARCH_SQL = text(
    f"CREATE INDEX IF NOT EXISTS {TITLE_SEARCH_INDEX_NAME} "
    "ON document USING gin (to_tsvector('english', title))"
)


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


class LlmUsage(Base):
    """What one `/query` cost. No question text or hash: counts only."""

    __tablename__ = "llm_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rag_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="classic")
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    answer_cached: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    retries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
