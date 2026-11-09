"""
Read-side corpus queries against the Postgres projection.

WHY THIS EXISTS ALONGSIDE `corpus.py`. `corpus.py` holds the whole chunk
metadata in the web process - 85,153 chunks, about 220 MB of JSON parsed into
Python objects - and answers the Corpus page by filtering lists. That is fine
at 24 documents and it is the wrong shape at 4,167: every filter is a full
scan in Python, every page is computed by slicing a sorted copy, and the
memory is paid by every worker.

This module answers the same questions with SQL. The database does the
filtering, the sorting and the counting, and the web process holds one page of
rows.

WHAT IT IS NOT. It is not retrieval, and nothing here is reachable from
`src/`. The pipeline reads the FAISS index and `chunk_metadata.json`; it does
not import this package and cannot query Postgres. Full-text search here is a
`tsvector` over DOCUMENT TITLES, for the dashboard's search box, and it must
never be wired into retrieval - which is BM25 plus a dense index plus a
cross-encoder, all measured. A title search is a navigation affordance for
someone browsing 4,167 documents.

EVERY QUERY IS SCOPED TO THE ACTIVE INDEX VERSION. Chunks are keyed
(index_version, chunk_id) so a new version can be staged while the old one
serves. A query that forgot the version filter would mix two corpora, and the
mixture would look like a corpus.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session

from ..core.logging import get_logger
from ..db.models import Chunk, Document, FetchRun, IndexVersion
from ..db.session import session_scope

logger = get_logger(__name__)

MAX_PAGE_SIZE = 200


@dataclass(frozen=True)
class DocumentFilters:
    """What the Corpus page can narrow by.

    `search` is a title query. It is deliberately separate from the facets:
    the facets are equality filters with indexes behind them, and the search
    is a full-text match whose cost is different in kind.
    """

    tier: str | None = None
    cancer_type: str | None = None
    license: str | None = None
    source: str | None = None
    search: str | None = None

    def describe(self) -> dict[str, str]:
        return {
            key: value
            for key, value in {
                "tier": self.tier,
                "cancer_type": self.cancer_type,
                "license": self.license,
                "source": self.source,
                "search": self.search,
            }.items()
            if value
        }


@dataclass
class Page:
    items: list[dict[str, Any]] = field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 25
    pages: int = 0
    query_ms: float = 0.0
    count_ms: float = 0.0


class CorpusDbRepository:
    """Queries against the projection. Stateless; takes sessions per call."""

    def __init__(self, dialect: str = "postgresql") -> None:
        # The dialect decides how a title search is expressed. Postgres gets
        # the GIN-backed tsvector; SQLite - local development only - gets a
        # LIKE scan, which is correct and slow and says so in the report.
        self.dialect = dialect

    # ------------------------------------------------------------- versions
    def active_version(self, session: Session) -> IndexVersion | None:
        """The version being served, or None if nothing has been activated.

        Newest-active-wins rather than erroring on two active rows: the loader
        is the only writer and enforces one, and degrading to "the newest one"
        beats refusing to serve the Corpus page over a bookkeeping anomaly.
        """
        return (
            session.execute(
                select(IndexVersion)
                .where(IndexVersion.is_active.is_(True))
                .order_by(IndexVersion.built_at.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )

    def versions(self, session: Session, limit: int = 10) -> list[IndexVersion]:
        return list(
            session.execute(
                select(IndexVersion).order_by(IndexVersion.built_at.desc()).limit(limit)
            ).scalars()
        )

    def available(self) -> bool:
        """Is there an active, non-empty projection to read?

        Used to decide whether to serve the Corpus page from SQL or from the
        in-memory repository. It must never raise: an unreachable database
        means "fall back", not "fail the request".
        """
        try:
            with session_scope() as session:
                version = self.active_version(session)
                return bool(version and version.chunk_count)
        except Exception as exc:
            logger.warning("corpus_projection_unavailable detail=%s", type(exc).__name__)
            return False

    # ------------------------------------------------------------ documents
    def _apply_filters(self, statement: Select[Any], filters: DocumentFilters) -> Select[Any]:
        if filters.tier:
            statement = statement.where(Document.tier == filters.tier)
        if filters.cancer_type:
            statement = statement.where(Document.cancer_type == filters.cancer_type)
        if filters.license:
            statement = statement.where(Document.license == filters.license)
        if filters.source:
            statement = statement.where(Document.source == filters.source)
        if filters.search:
            statement = statement.where(self._title_match(filters.search))
        return statement

    def _title_match(self, query: str) -> Any:
        """Title search, by dialect.

        Postgres: `to_tsvector('english', title) @@ plainto_tsquery(...)`,
        which uses `ix_document_title_gin`. `plainto_tsquery` rather than
        `to_tsquery` because the input comes from a search box and
        `to_tsquery` raises a syntax error on ordinary prose like
        "breast cancer treatment" - a search box that 500s on a space is not a
        search box.

        SQLite: a case-insensitive LIKE, which is a full scan. Correct,
        unindexed, and only ever used in local development.
        """
        if self.dialect == "postgresql":
            return text(
                "to_tsvector('english', document.title) @@ plainto_tsquery('english', :title_query)"
            ).bindparams(title_query=query)
        pattern = f"%{query.lower()}%"
        return or_(func.lower(Document.title).like(pattern))

    def list_documents(
        self,
        session: Session,
        filters: DocumentFilters | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> Page:
        filters = filters or DocumentFilters()
        page = max(1, page)
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))

        # Counted separately and TIMED separately, because the two have
        # different costs and conflating them hides which one is slow: an
        # exact COUNT over a filtered set cannot use the index-only path that
        # the page query can.
        started = time.perf_counter()
        total = (
            session.scalar(self._apply_filters(select(func.count()).select_from(Document), filters))
            or 0
        )
        count_ms = (time.perf_counter() - started) * 1000.0

        started = time.perf_counter()
        rows = (
            session.execute(
                self._apply_filters(select(Document), filters)
                # Ordered by (tier, id) to match `ix_document_tier_id`, so the
                # default listing is an index scan rather than a sort.
                .order_by(Document.tier, Document.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .scalars()
            .all()
        )
        query_ms = (time.perf_counter() - started) * 1000.0

        return Page(
            items=[self._document_row(row) for row in rows],
            total=int(total),
            page=page,
            page_size=page_size,
            pages=(int(total) + page_size - 1) // page_size,
            query_ms=round(query_ms, 3),
            count_ms=round(count_ms, 3),
        )

    @staticmethod
    def _document_row(row: Document) -> dict[str, Any]:
        return {
            "document_id": row.id,
            "title": row.title,
            "source_tier": row.tier,
            "cancer_type": row.cancer_type,
            "source": row.source,
            "license": row.license,
            "source_url": row.source_url,
            "words": row.word_count,
            "file_path": row.file_path,
            "fetched_at": row.fetched_at,
            "first_indexed_version": row.first_indexed_version,
        }

    def get_document(
        self, session: Session, document_id: str, index_version: str
    ) -> dict[str, Any] | None:
        row = session.get(Document, document_id)
        if row is None:
            return None
        chunk_count = (
            session.scalar(
                select(func.count())
                .select_from(Chunk)
                .where(
                    Chunk.index_version == index_version,
                    Chunk.document_id == document_id,
                )
            )
            or 0
        )
        sections = list(
            session.execute(
                select(Chunk.section)
                .where(
                    Chunk.index_version == index_version,
                    Chunk.document_id == document_id,
                )
                .order_by(Chunk.faiss_position)
            ).scalars()
        )
        payload = self._document_row(row)
        payload["chunks"] = int(chunk_count)
        # Deduplicated in order: a document's sections repeat across its
        # chunks, and the page wants the outline, not one entry per chunk.
        payload["sections"] = list(dict.fromkeys(sections))
        return payload

    # --------------------------------------------------------------- chunks
    def list_chunks(
        self,
        session: Session,
        document_id: str,
        index_version: str,
        page: int = 1,
        page_size: int = 25,
    ) -> Page:
        page = max(1, page)
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        scope = (
            Chunk.index_version == index_version,
            Chunk.document_id == document_id,
        )

        started = time.perf_counter()
        total = session.scalar(select(func.count()).select_from(Chunk).where(*scope)) or 0
        count_ms = (time.perf_counter() - started) * 1000.0

        started = time.perf_counter()
        rows = (
            session.execute(
                select(Chunk)
                .where(*scope)
                .order_by(Chunk.faiss_position)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .scalars()
            .all()
        )
        query_ms = (time.perf_counter() - started) * 1000.0

        return Page(
            items=[self._chunk_row(row) for row in rows],
            total=int(total),
            page=page,
            page_size=page_size,
            pages=(int(total) + page_size - 1) // page_size,
            query_ms=round(query_ms, 3),
            count_ms=round(count_ms, 3),
        )

    def get_chunk(
        self, session: Session, chunk_id: str, index_version: str
    ) -> dict[str, Any] | None:
        row = session.get(Chunk, {"index_version": index_version, "chunk_id": chunk_id})
        return self._chunk_row(row) if row is not None else None

    @staticmethod
    def _chunk_row(row: Chunk) -> dict[str, Any]:
        return {
            "chunk_id": row.chunk_id,
            "document_id": row.document_id,
            "faiss_position": row.faiss_position,
            "section": row.section,
            "section_role": row.section_role,
            "token_count": row.token_count,
            "text": row.text,
        }

    # ---------------------------------------------------------------- facets
    def facets(self, session: Session) -> dict[str, list[dict[str, Any]]]:
        """Distinct filter values with counts, for the filter controls.

        One grouped query per facet rather than one query returning all three:
        a single query would have to cross-join the groupings and would report
        combinations rather than totals.
        """
        out: dict[str, list[dict[str, Any]]] = {}
        for name, column in (
            ("tiers", Document.tier),
            ("cancer_types", Document.cancer_type),
            ("licenses", Document.license),
            ("sources", Document.source),
        ):
            rows = session.execute(
                select(column, func.count()).group_by(column).order_by(func.count().desc())
            ).all()
            out[name] = [
                {"value": value, "documents": int(count)}
                for value, count in rows
                if value is not None
            ]
        return out

    # ----------------------------------------------------------------- stats
    def stats(self, session: Session, index_version: str) -> dict[str, Any]:
        documents = session.scalar(select(func.count()).select_from(Document)) or 0
        chunks = (
            session.scalar(
                select(func.count()).select_from(Chunk).where(Chunk.index_version == index_version)
            )
            or 0
        )
        words = session.scalar(select(func.sum(Document.word_count))) or 0

        by_tier = session.execute(
            select(Document.tier, func.count(), func.sum(Document.word_count))
            .group_by(Document.tier)
            .order_by(func.count().desc())
        ).all()

        chunks_by_tier = session.execute(
            select(Document.tier, func.count())
            .join(Chunk, Chunk.document_id == Document.id)
            .where(Chunk.index_version == index_version)
            .group_by(Document.tier)
        ).all()
        chunk_counts = {tier: int(count) for tier, count in chunks_by_tier}

        return {
            "documents": int(documents),
            "chunks": int(chunks),
            "words": int(words),
            "index_version": index_version,
            "tiers": [
                {
                    "tier": tier,
                    "documents": int(count),
                    "words": int(tier_words or 0),
                    "chunks": chunk_counts.get(tier, 0),
                }
                for tier, count, tier_words in by_tier
            ],
        }

    def fetch_runs(self, session: Session, limit: int = 20) -> list[dict[str, Any]]:
        rows = (
            session.execute(
                select(FetchRun).order_by(FetchRun.finished_at.desc().nullslast()).limit(limit)
            )
            .scalars()
            .all()
        )
        return [
            {
                "id": row.id,
                "tier": row.tier,
                "source": row.source,
                "started_at": row.started_at,
                "finished_at": row.finished_at,
                "fetched": row.fetched,
                "skipped": row.skipped,
                "errors": row.errors,
            }
            for row in rows
        ]


# The fields `IndexInfo` accepts, minus `index_version`, which the endpoint
# supplies. Filtering rather than hoping the stored payload matches: the
# statistics blob is whatever the in-memory repository produced at load time,
# and an extra key there would become a TypeError in a request handler.
def _index_info_fields() -> frozenset[str]:
    from ..schemas.corpus import IndexInfo

    return frozenset(IndexInfo.model_fields) - {"index_version"}


_INDEX_INFO_FIELDS = _index_info_fields()


# ==========================================================================
# Adapter: the in-memory repository's read interface, backed by SQL
# ==========================================================================
class CorpusProjectionAdapter:
    """Drop-in replacement for `CorpusRepository`'s read methods.

    WHY AN ADAPTER RATHER THAN CHANGING THE ENDPOINTS. The corpus endpoints
    already have the right shape - server-side paging, capped page size,
    filters as query parameters - and their response models are generated into
    the TypeScript client. Rewriting them to speak SQL would churn the API
    contract to change where the rows come from, which is not a change to the
    contract at all.

    So this returns the same `DocumentRecord` and `ChunkRecord` dataclasses the
    in-memory repository returns, and `service/state.py` chooses between the
    two at startup. The endpoint code is identical in both cases, which is
    also what makes them comparable: the same request, the same response, one
    reading a Python list and one reading Postgres.

    FALLS BACK, NEVER FAILS. If the projection is missing or stale, the
    in-memory repository serves. A dashboard that cannot list documents
    because a projection has not been loaded would be a worse product than one
    that reads a JSON file slowly.
    """

    def __init__(self, repository: CorpusDbRepository, index_version: str) -> None:
        self.repository = repository
        self.index_version = index_version

    # The in-memory repository exposes these; the endpoints use them.
    def list_documents(
        self,
        *,
        tier: str | None = None,
        cancer_type: str | None = None,
        source: str | None = None,
        license_filter: str | None = None,
        search: str | None = None,
        sort: str = "title",
        order: str = "asc",
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[Any], int]:
        from .corpus import DocumentRecord

        filters = DocumentFilters(
            tier=tier,
            cancer_type=cancer_type,
            license=license_filter,
            source=source,
            search=search,
        )
        with session_scope() as session:
            result = self.repository.list_documents(
                session, filters, page=page, page_size=page_size
            )
            # Chunk counts for just this page. A LEFT JOIN on the listing
            # query would make the COUNT(*) half count chunk rows instead of
            # documents, which is the classic join-then-count bug; fetching
            # them for 25 ids afterwards is one extra indexed query.
            ids = [item["document_id"] for item in result.items]
            counts: dict[str, tuple[int, int]] = {}
            if ids:
                rows = session.execute(
                    select(
                        Chunk.document_id,
                        func.count(),
                        func.coalesce(func.sum(Chunk.token_count), 0),
                    )
                    .where(
                        Chunk.index_version == self.index_version,
                        Chunk.document_id.in_(ids),
                    )
                    .group_by(Chunk.document_id)
                ).all()
                counts = {
                    document_id: (int(count), int(tokens)) for document_id, count, tokens in rows
                }

        records = [
            DocumentRecord(
                document_id=item["document_id"],
                title=item["title"],
                source_tier=item["source_tier"],
                chunk_count=counts.get(item["document_id"], (0, 0))[0],
                token_total=counts.get(item["document_id"], (0, 0))[1],
                sections=[],
                source_url=item["source_url"],
                cancer_type=item["cancer_type"],
                source=item["source"],
                license=item["license"],
                words=item["words"],
                fetched_at=item["fetched_at"],
                content_hash=None,
                path=item["file_path"],
            )
            for item in result.items
        ]
        return records, result.total

    def get_document(self, document_id: str) -> Any | None:
        from .corpus import DocumentRecord

        with session_scope() as session:
            payload = self.repository.get_document(session, document_id, self.index_version)
            if payload is None:
                return None
            tokens = (
                session.scalar(
                    select(func.coalesce(func.sum(Chunk.token_count), 0)).where(
                        Chunk.index_version == self.index_version,
                        Chunk.document_id == document_id,
                    )
                )
                or 0
            )
        return DocumentRecord(
            document_id=payload["document_id"],
            title=payload["title"],
            source_tier=payload["source_tier"],
            chunk_count=payload["chunks"],
            token_total=int(tokens),
            sections=payload["sections"],
            source_url=payload["source_url"],
            cancer_type=payload["cancer_type"],
            source=payload["source"],
            license=payload["license"],
            words=payload["words"],
            fetched_at=payload["fetched_at"],
            content_hash=None,
            path=payload["file_path"],
        )

    def document_chunks(
        self, document_id: str, *, page: int = 1, page_size: int = 25
    ) -> tuple[list[Any], int]:
        """Named to match the in-memory repository, keyword-only like it."""
        with session_scope() as session:
            result = self.repository.list_chunks(
                session,
                document_id,
                self.index_version,
                page=page,
                page_size=page_size,
            )
        return [self._as_chunk(item) for item in result.items], result.total

    def chunk_position(self, chunk_id: str) -> int | None:
        """The chunk's ordinal WITHIN its document, 1-based.

        Not `faiss_position`, which is the index-wide offset. The endpoint
        shows "chunk 4 of 73", so it wants the position in the document, and
        conflating the two would display an offset of 41,882 to a reader.

        Derived by counting how many of the document's chunks sit at or before
        this one, which is one indexed query rather than fetching the whole
        document's chunk list.
        """
        with session_scope() as session:
            row = session.execute(
                select(Chunk.document_id, Chunk.faiss_position).where(
                    Chunk.index_version == self.index_version,
                    Chunk.chunk_id == chunk_id,
                )
            ).first()
            if row is None:
                return None
            document_id, position = row
            earlier = (
                session.scalar(
                    select(func.count())
                    .select_from(Chunk)
                    .where(
                        Chunk.index_version == self.index_version,
                        Chunk.document_id == document_id,
                        Chunk.faiss_position <= position,
                    )
                )
                or 0
            )
        return int(earlier)

    def statistics(self) -> dict[str, Any]:
        """The stats payload the loader precomputed for this version.

        Read from one row rather than aggregated per request. See the comment
        on `IndexVersion.statistics` for why that is safe here and is not the
        usual derived-data trap: the row is keyed by index version, the loader
        is its only writer, and the value is immutable for the life of the key.

        If the stored payload is absent - a projection loaded before this
        column existed - the aggregate is computed in SQL as a fallback, which
        is slower and correct. It returns a partial payload rather than
        raising, and says which fields it could not produce.
        """
        with session_scope() as session:
            version = session.get(IndexVersion, self.index_version)
            if version is not None and version.statistics:
                stored = dict(version.statistics)
                # `index` is stored inside the same blob for `index_info()` to
                # read, but the stats ENDPOINT builds its own `index` field -
                # returning this one too raises
                # `CorpusStatsResponse() got multiple values for keyword
                # argument 'index'`. Same one-owner-per-field rule as
                # `index_version` above.
                stored.pop("index", None)
                return stored
            logger.warning("corpus_statistics_not_precomputed version=%s", self.index_version)
            stats = self.repository.stats(session, self.index_version)
            facets = self.repository.facets(session)
        stats["cancer_types"] = [
            {
                "key": row["value"],
                "label": row["value"],
                "documents": row["documents"],
                "chunks": None,
                "share_of_documents_percent": None,
            }
            for row in facets.get("cancer_types", [])
        ]
        stats["not_precomputed"] = (
            "Computed in SQL because this index version predates the stored "
            "statistics payload. Re-run scripts/load_corpus_to_db.py to "
            "precompute it. Chunk-size percentiles are unavailable this way."
        )
        return stats

    def facets(self) -> dict[str, list[str]]:
        """Distinct filter values as plain strings, for the UI's dropdowns.

        Note the shape difference from `CorpusDbRepository.facets`, which
        returns values WITH counts: the endpoint's response model is a list of
        strings, and changing it would churn the generated TypeScript client
        to add a number no control displays. The counted version is there for
        the benchmark and for anything that wants it later.
        """
        with session_scope() as session:
            counted = self.repository.facets(session)
        return {
            "tiers": [row["value"] for row in counted.get("tiers", [])],
            "cancer_types": [row["value"] for row in counted.get("cancer_types", [])],
            "sources": [row["value"] for row in counted.get("sources", [])],
            "licenses": [row["value"] for row in counted.get("licenses", [])],
        }

    @property
    def document_count(self) -> int:
        with session_scope() as session:
            return int(session.scalar(select(func.count()).select_from(Document)) or 0)

    @property
    def chunk_count(self) -> int:
        with session_scope() as session:
            return int(
                session.scalar(
                    select(func.count())
                    .select_from(Chunk)
                    .where(Chunk.index_version == self.index_version)
                )
                or 0
            )

    def index_info(self) -> dict[str, Any]:
        """Build metadata for the active version, from its row."""
        with session_scope() as session:
            version = session.get(IndexVersion, self.index_version)
            if version is None:
                return {"index_version": self.index_version}
            stored = dict(version.statistics or {})
            raw_info = stored.get("index")
            info: dict[str, Any] = raw_info if isinstance(raw_info, dict) else {}
            # `index_version` is deliberately NOT in this dict. The endpoint
            # stamps it from the loaded pipeline state, and returning it here
            # too raises `IndexInfo() got multiple values for keyword argument
            # 'index_version'` - the same collision shape as the eval-run
            # endpoint had. One owner per field.
            return {
                key: value
                for key, value in {
                    **info,
                    "built_at": version.built_at,
                    "git_commit": version.git_commit,
                    "corpus_hash": version.corpus_hash,
                }.items()
                if key in _INDEX_INFO_FIELDS
            }

    def get_chunk(self, chunk_id: str) -> Any | None:
        with session_scope() as session:
            payload = self.repository.get_chunk(session, chunk_id, self.index_version)
        return self._as_chunk(payload) if payload else None

    @staticmethod
    def _as_chunk(payload: dict[str, Any]) -> Any:
        """A chunk shaped like the one the endpoints already serialise.

        `indexed_text` is NOT reconstructed here. The in-memory repository has
        it because it holds the chunk objects; the projection deliberately does
        not store it, because it is derivable (title + section + body) and
        storing a derived copy is how two sources of truth start. The endpoint
        reports it as absent rather than inventing it.
        """
        from src.chunking import Chunk as PipelineChunk

        return PipelineChunk(
            chunk_id=payload["chunk_id"],
            document_id=payload["document_id"],
            source_tier=payload["document_id"].partition("/")[0],
            title="",
            section=payload["section"],
            text=payload["text"],
            doc_path="",
            token_count=payload["token_count"],
            section_role=payload["section_role"],
        )
