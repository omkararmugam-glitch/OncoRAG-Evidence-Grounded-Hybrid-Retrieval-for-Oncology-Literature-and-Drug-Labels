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
from typing import Any

from .core.cache import AnswerCache
from .core.config import Settings
from .core.errors import IndexUnavailableError
from .core.executor import BoundedExecutor
from .core.logging import get_logger
from .repositories.corpus import CorpusRepository

logger = get_logger(__name__)

_executor: BoundedExecutor | None = None
_cache: AnswerCache | None = None
_corpus: CorpusRepository | None = None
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


def get_corpus() -> CorpusRepository:
    if _corpus is None:
        raise IndexUnavailableError("The service is still starting up.")
    return _corpus


def uptime_seconds() -> float:
    import time

    return 0.0 if not _started_at else time.time() - _started_at


def shutdown_state() -> None:
    global _executor, _cache, _corpus
    if _executor is not None:
        _executor.shutdown(wait=True)
    _executor = None
    _cache = None
    _corpus = None
