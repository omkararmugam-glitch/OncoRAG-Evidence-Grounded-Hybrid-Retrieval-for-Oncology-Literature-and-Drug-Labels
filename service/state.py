"""
Process-wide singletons that the lifespan handler builds and handlers read.

These are module-level rather than FastAPI dependencies for one reason: they
are expensive, process-scoped objects with a lifecycle (a thread pool, a Redis
connection, an indexed view of 85,000 chunks), and a dependency that
constructed any of them per request would be a performance bug disguised as
idiomatic code.

Each accessor raises a clear error when called before startup, so a wiring
mistake surfaces as "the service is still starting" rather than an
AttributeError inside a handler.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from .core.cache import AnswerCache
from .core.config import Settings
from .core.errors import IndexUnavailableError
from .core.executor import BoundedExecutor
from .core.logging import get_logger
from .repositories.corpus import CorpusRepository

logger = get_logger(__name__)

_executor: BoundedExecutor | None = None
_cache: AnswerCache | None = None


@runtime_checkable
class CorpusReader(Protocol):
    """What the corpus endpoints need from a corpus reader.

    Both implementations satisfy it: `CorpusRepository` (in-memory, reads the
    chunk metadata) and `CorpusProjectionAdapter` (SQL, reads Postgres).
    Written as a Protocol rather than a base class because the in-memory one
    predates the projection by a whole phase of the project and should not
    have to inherit from something to keep working - and because mypy then
    checks that both still match, which a duck-typed `Any` would not.
    """

    def list_documents(
        self,
        *,
        tier: str | None = ...,
        cancer_type: str | None = ...,
        source: str | None = ...,
        license_filter: str | None = ...,
        search: str | None = ...,
        sort: str = ...,
        order: str = ...,
        page: int = ...,
        page_size: int = ...,
    ) -> tuple[list[Any], int]: ...

    def get_document(self, document_id: str) -> Any | None: ...

    def document_chunks(
        self, document_id: str, *, page: int = ..., page_size: int = ...
    ) -> tuple[list[Any], int]: ...

    def get_chunk(self, chunk_id: str) -> Any | None: ...

    def chunk_position(self, chunk_id: str) -> int | None: ...

    def statistics(self) -> dict[str, Any]: ...

    def index_info(self) -> dict[str, Any]: ...

    def facets(self) -> dict[str, list[str]]: ...

    @property
    def document_count(self) -> int: ...


_corpus: CorpusRepository | None = None
_corpus_projection: CorpusReader | None = None
_started_at: float = 0.0


def init_state(settings: Settings, chunks: list[Any], index_dir: Path) -> None:
    """Build the singletons. Called once, from the lifespan handler."""
    global _executor, _cache, _corpus, _started_at
    import time

    _started_at = time.time()
    _executor = BoundedExecutor(settings)
    _cache = AnswerCache(settings)
    _cache.connect()
    rebuild_corpus(chunks, index_dir)

    # The rate limiter shares the cache's Redis connection when there is one,
    # so a deployment has one Redis client rather than two, and limits are
    # shared across instances instead of being per-process.
    from .core.security import get_rate_limiter

    client = _cache.client()
    if client is not None:
        get_rate_limiter().attach_redis(client)
        logger.info("rate_limiter_using_redis")
    else:
        logger.warning(
            "rate_limiter_in_memory",
            extra={
                "note": "limits are per process; behind several instances the "
                "effective global limit is per-instance x instances"
            },
        )


def rebuild_corpus(chunks: list[Any], index_dir: Path) -> None:
    """Re-index the corpus view. Called on startup and after an index swap.

    Must run after a swap: otherwise the corpus browser keeps serving the
    previous index's documents while retrieval uses the new one, and the two
    pages of the dashboard disagree about what the corpus contains.
    """
    global _corpus
    from src.config import CONFIG

    # The manifest directory belongs to the PIPELINE's layout, not the
    # service's: it is written by the fetchers alongside the corpus. Taking it
    # from src.config rather than hard-coding a relative path means the view
    # follows the corpus if the project root moves.
    manifest_dir = Path(CONFIG.project_root) / "data" / "manifests"
    _corpus = CorpusRepository(chunks=chunks, manifest_dir=manifest_dir, index_dir=index_dir)
    logger.info(
        "corpus_view_built",
        extra={
            "documents": _corpus.document_count,
            "chunks": _corpus.chunk_count,
        },
    )


def get_executor() -> BoundedExecutor:
    if _executor is None:
        raise IndexUnavailableError("The service is still starting up.")
    return _executor


def get_cache() -> AnswerCache:
    if _cache is None:
        raise IndexUnavailableError("The service is still starting up.")
    return _cache


def get_corpus() -> CorpusReader:
    """The corpus reader: the Postgres projection when it is loaded and
    active, otherwise the in-memory one.

    BOTH IMPLEMENT THE SAME READ INTERFACE, so the endpoints are identical in
    either case - which is also what makes the two comparable. The choice is
    made once, at startup, and recorded in a log line.

    WHY THE PROJECTION IS PREFERRED, and the measurement that makes it
    arguable: the in-memory repository is actually FASTER per query at this
    corpus size (0.8-4 ms against 7-9 ms), because 4,167 documents fit
    comfortably in RAM and SQL adds a round trip. What it costs is 588 MB
    resident in every worker and 3.6 s of startup, and both of those grow with
    the corpus while the database's cost grows with the size of the page
    returned. Numbers in evaluation/results/corpus_db_latency.json.

    FALLING BACK IS NEVER AN ERROR. A dashboard that cannot list documents
    because a projection has not been loaded would be worse than one that
    reads a JSON file slowly.
    """
    if _corpus_projection is not None:
        return _corpus_projection
    if _corpus is None:
        raise IndexUnavailableError("The service is still starting up.")
    return _corpus


def attach_corpus_projection(index_version: str) -> bool:
    """Use the Postgres projection for corpus reads, if it is usable.

    Called from the lifespan handler after the index is loaded. Returns
    whether it attached, so startup can log which reader is serving.

    The projection must be ACTIVE and must match the index version the
    pipeline loaded. A projection for a different version would describe a
    different corpus than the one answering questions, and the Corpus page
    would disagree with the Trace page about what a chunk says.
    """
    global _corpus_projection

    from .repositories.corpus_db import CorpusDbRepository, CorpusProjectionAdapter

    settings = get_settings_for_state()
    dialect = "sqlite" if settings.is_sqlite else "postgresql"
    repository = CorpusDbRepository(dialect=dialect)

    try:
        with_session = repository.available()
    except Exception as exc:
        logger.warning("corpus_projection_check_failed detail=%s", type(exc).__name__)
        return False
    if not with_session:
        logger.info(
            "corpus_projection_absent",
            extra={"note": "serving the Corpus page from the in-memory index"},
        )
        return False

    from .db.session import session_scope

    try:
        with session_scope() as session:
            active = repository.active_version(session)
            active_version = active.version if active else None
            doc_count = active.doc_count if active else 0
    except Exception as exc:
        logger.warning("corpus_projection_read_failed detail=%s", type(exc).__name__)
        return False

    if active_version != index_version:
        logger.warning(
            "corpus_projection_version_mismatch",
            extra={
                "projection": active_version,
                "index": index_version,
                "note": (
                    "the projection describes a different build; serving the "
                    "Corpus page from the in-memory index. Run "
                    "scripts/load_corpus_to_db.py"
                ),
            },
        )
        return False

    _corpus_projection = CorpusProjectionAdapter(repository, index_version)
    logger.info(
        "corpus_projection_attached",
        extra={"index_version": index_version, "documents": doc_count},
    )
    return True


def get_settings_for_state() -> Any:
    from .core.config import get_settings

    return get_settings()


def uptime_seconds() -> float:
    import time

    return 0.0 if not _started_at else time.time() - _started_at


def shutdown_state() -> None:
    global _corpus_projection
    _corpus_projection = None
    global _executor, _cache, _corpus
    if _executor is not None:
        _executor.shutdown(wait=True)
    _executor = None
    _cache = None
    _corpus = None
