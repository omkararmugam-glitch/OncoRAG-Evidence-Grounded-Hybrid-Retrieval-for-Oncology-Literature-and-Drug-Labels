"""
The one module that owns the pipeline objects.

Everything else in the service talks to this. That boundary is the point: if
several modules each imported `src/` and built their own retriever, the
process would hold several copies of a 2.4 GB model set, and "the index was
hot-swapped" would mean different things in different handlers.

RESPONSIBILITIES
  - load the pipeline once, in the lifespan handler, and warm both models
    before the app accepts traffic;
  - hold the ACTIVE index and swap it atomically on request, keeping the old
    one serving until the new one passes a readiness check;
  - expose the derived index version, the config fingerprint and the prompt
    version that the cache key is built from.

WHAT IT DOES NOT DO
  - it never constructs a different pipeline `Config`. The service has its own
    settings object for hosting concerns; retrieval configuration belongs to
    `src/config.py` and is the subject of measured results. A service setting
    must never be able to change a retrieval outcome.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.cache import config_fingerprint, prompt_version
from ..core.errors import IndexUnavailableError
from ..core.logging import get_logger

logger = get_logger(__name__)

# Questions used to warm the models and to verify a newly loaded index. Chosen
# to exercise both retrievers and the cross-encoder, and to be answerable from
# any oncology corpus - a warm-up query that returns nothing would make a
# readiness check fail for the wrong reason.
_WARMUP_QUERIES = (
    "What are the symptoms of breast cancer?",
    "How is colon cancer staged?",
)


@dataclass
class PipelineState:
    """A loaded, warmed pipeline and everything derived from it."""

    pipeline: Any
    retriever: Any
    index_version: str
    documents: int
    chunks: int
    config_hash: str
    prompt_hash: str
    provider_name: str
    model_name: str
    llm_available: bool
    loaded_at: float
    index_dir: str

    @property
    def mode(self) -> str:
        return "full" if self.llm_available else "retrieval_only"


class PipelineManager:
    """Owns the active PipelineState and the swap protocol."""

    def __init__(self) -> None:
        self._state: PipelineState | None = None
        self._lock = threading.RLock()
        self._warmed = False
        self._models_warm = False

    # ------------------------------------------------------------------ load
    def load(self, *, warm: bool = True) -> PipelineState:
        """Load the pipeline and warm the models. Called from lifespan."""
        state = self._build_state(index_dir=None)
        if warm:
            self._warm(state)
        with self._lock:
            self._state = state
        logger.info(
            "pipeline_loaded",
            extra={
                "index_version": state.index_version,
                "documents": state.documents,
                "chunks": state.chunks,
                "mode": state.mode,
                "provider": state.provider_name,
                "model": state.model_name,
            },
        )
        return state

    def _build_state(self, index_dir: str | None) -> PipelineState:
        """Construct a pipeline, optionally against a different index dir.

        A different directory means building a fresh `Config`, which is the
        one place the service does so - and it changes ONLY the index path.
        Every retrieval-affecting value is inherited from the module-level
        CONFIG, so a reload cannot alter behaviour.
        """
        from src.config import CONFIG
        from src.hybrid_retrieval import HybridRetriever
        from src.llm_provider import (
            FACTOR_SYSTEM_PROMPT,
            GROUNDED_SYSTEM_PROMPT,
            MULTI_TIER_SYSTEM_PROMPT,
            get_llm_provider,
        )
        from src.pipeline import RAGPipeline
        from src.vector_index import IndexNotBuiltError

        config = CONFIG
        if index_dir:
            import dataclasses

            config = dataclasses.replace(CONFIG, index_dir=Path(index_dir))

        try:
            retriever = HybridRetriever.load(config)
        except IndexNotBuiltError as exc:
            raise IndexUnavailableError(
                "The search index is not built. The service cannot answer questions until it is.",
                log_detail=str(exc),
            ) from exc

        provider = get_llm_provider(config)
        pipeline = RAGPipeline(retriever=retriever, provider=provider, config=config)

        documents = 0
        try:
            import json

            manifest = json.loads(Path(config.manifest_path).read_text(encoding="utf-8"))
            documents = len(manifest.get("documents", {}))
        except Exception:
            logger.warning("manifest_unreadable_document_count_unknown")

        available = False
        try:
            available = provider.is_available() and provider.name != "none"
        except Exception:
            # A provider that raises while being asked whether it is available
            # is not available. Retrieval-only is a first-class mode, so this
            # is not an error.
            logger.warning("llm_availability_check_failed")

        return PipelineState(
            pipeline=pipeline,
            retriever=retriever,
            index_version=pipeline.index_version,
            documents=documents,
            chunks=retriever.chunk_count,
            config_hash=config_fingerprint(config),
            prompt_hash=prompt_version(
                GROUNDED_SYSTEM_PROMPT, MULTI_TIER_SYSTEM_PROMPT, FACTOR_SYSTEM_PROMPT
            ),
            provider_name=provider.name,
            model_name=getattr(provider, "model", "unknown"),
            llm_available=available,
            loaded_at=time.time(),
            index_dir=str(config.index_dir),
        )

    def _warm(self, state: PipelineState) -> None:
        """Force both transformer models to load and run once.

        This is what makes concurrent requests pure readers: `EmbeddingModel`
        and `CrossEncoderReranker` both build their model lazily on first use
        (`self._model = ...`), and that write is the only mutation in the
        query path. Warming it here means it happens once, before any
        concurrency - see docs/adr/0006-concurrency-model.md.

        It also moves a ~15 second first-request penalty off the first real
        user, and makes `/readyz` meaningful: a container that reports ready
        can actually serve.
        """
        started = time.perf_counter()
        for query in _WARMUP_QUERIES:
            state.retriever.retrieve(query, method="hybrid_rerank")
        self._models_warm = True
        logger.info(
            "models_warmed",
            extra={"seconds": round(time.perf_counter() - started, 2)},
        )

    # ----------------------------------------------------------------- access
    @property
    def state(self) -> PipelineState:
        with self._lock:
            if self._state is None:
                raise IndexUnavailableError(
                    "The service is still starting up and cannot answer yet."
                )
            return self._state

    @property
    def loaded(self) -> bool:
        with self._lock:
            return self._state is not None

    @property
    def models_warm(self) -> bool:
        return self._models_warm

    # ------------------------------------------------------------------ swap
    def reload(
        self, *, index_dir: str | None = None, expected_version: str | None = None
    ) -> dict[str, Any]:
        """Atomically swap in a new index, or change nothing.

        THE SAFETY PROPERTY: the new index is fully loaded and verified BEFORE
        the swap, and the swap is a single assignment under a lock. If
        anything fails - missing files, a readiness query that returns
        nothing, a version that is not what the operator expected - the old
        state is still the active one and traffic was never affected.

        That ordering is the whole design. Swapping first and validating after
        would mean a bad index serves requests for however long validation
        takes, and a failed validation would leave nothing to roll back to.
        """
        previous = self.state
        detail: str | None = None

        try:
            candidate = self._build_state(index_dir=index_dir)
        except IndexUnavailableError as exc:
            return {
                "swapped": False,
                "ready": False,
                "previous_index_version": previous.index_version,
                "new_index_version": None,
                "readiness_check": "index load failed",
                "detail": exc.public_message,
            }

        if expected_version and candidate.index_version != expected_version:
            return {
                "swapped": False,
                "ready": True,
                "previous_index_version": previous.index_version,
                "new_index_version": candidate.index_version,
                "readiness_check": "version guard",
                "detail": (
                    f"Index reports {candidate.index_version!r}, expected "
                    f"{expected_version!r}. Nothing was changed."
                ),
            }

        if candidate.index_version == previous.index_version:
            detail = (
                "The new index has the same version as the live one, so the "
                "corpus is unchanged. Swapped anyway, which is a no-op."
            )

        # Readiness check: the new index must actually answer. An index that
        # loads but returns nothing is the failure mode of a half-written
        # build, and it would otherwise be promoted happily.
        try:
            results = candidate.retriever.retrieve(_WARMUP_QUERIES[0], method="hybrid_rerank")
            if not results:
                raise RuntimeError("readiness query returned no results")
            if candidate.chunks <= 0:
                raise RuntimeError("new index reports zero chunks")
        except Exception as exc:
            logger.error(
                "index_reload_readiness_failed",
                extra={"detail": type(exc).__name__},
                exc_info=True,
            )
            return {
                "swapped": False,
                "ready": False,
                "previous_index_version": previous.index_version,
                "new_index_version": candidate.index_version,
                "readiness_check": (
                    "failed: the new index loaded but did not return results "
                    "for a known-answerable question. The previous index is "
                    "still serving."
                ),
                "detail": type(exc).__name__,
            }

        with self._lock:
            self._state = candidate

        logger.info(
            "index_swapped",
            extra={
                "previous_index_version": previous.index_version,
                "new_index_version": candidate.index_version,
                "documents": candidate.documents,
                "chunks": candidate.chunks,
            },
        )
        return {
            "swapped": True,
            "ready": True,
            "previous_index_version": previous.index_version,
            "new_index_version": candidate.index_version,
            "documents": candidate.documents,
            "chunks": candidate.chunks,
            "readiness_check": (
                "passed: new index loaded, chunk count non-zero, and a "
                "known-answerable question returned results before the swap"
            ),
            "detail": detail,
        }


MANAGER = PipelineManager()
