"""
Hybrid retrieval: dense + sparse, fused with RRF.

This module owns the retrieval half of the pipeline and exposes every stage
separately, because evaluate.py needs to compare them:

    retrieve_vector()  - dense only
    retrieve_bm25()    - sparse only
    retrieve_hybrid()  - both, fused with RRF (reranker optional)

The reranker itself lives in reranker.py; this module just calls it when asked,
which keeps the fusion logic testable without loading a cross-encoder.
"""

from __future__ import annotations

import time

from dataclasses import dataclass

from .bm25_index import BM25Index
from .chunking import Chunk
from .config import CONFIG, Config
from .embeddings import EmbeddingModel, get_embedding_model
from .logging_config import get_logger
from .rrf import FusedResult, fuse
from .vector_index import VectorIndex
from .vector_store import open_vector_store

logger = get_logger(__name__)


@dataclass
class RetrievedChunk:
    """A chunk plus the full provenance of how it was retrieved.

    Carrying the stage-by-stage scores costs nothing and makes the retrieval
    path inspectable - query.py can print exactly why a chunk surfaced.
    """

    chunk: Chunk
    score: float                       # the score of the final ranking stage
    method: str                        # "vector" | "bm25" | "hybrid" | "hybrid+rerank"
    vector_score: float | None = None
    bm25_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    # Cross-encoder score before any section boost, and the boost applied.
    # Kept separate so the trace can show exactly what the rule changed.
    rerank_base_score: float | None = None
    rerank_boost: float = 0.0
    ranks: dict[str, int] | None = None

    @property
    def chunk_id(self) -> str:
        return self.chunk.chunk_id


class HybridRetriever:
    """Owns the two indexes and the fusion logic."""

    def __init__(
        self,
        vector_index: VectorIndex,
        bm25_index: BM25Index,
        embedding_model: EmbeddingModel | None = None,
        config: Config = CONFIG,
    ) -> None:
        self.config = config
        self.vector_index = vector_index
        self.bm25_index = bm25_index
        self.embedding_model = embedding_model or get_embedding_model(config)
        self._reranker = None  # lazily constructed, see _get_reranker()

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, config: Config = CONFIG) -> "HybridRetriever":
        """Load both indexes and sanity-check that they agree.

        THE ONLY LINE THE PLUGGABLE BACKEND CHANGED. `open_vector_store` reads
        VECTOR_BACKEND and returns `FaissFlatStore` (the default, which simply
        holds a `VectorIndex` and forwards to it) or `QdrantStore`. Everything
        below this line is unchanged: `retrieve_vector` still calls
        `search_pairs(vector, k)` and gets `[(chunk, score)]`, BM25 is
        untouched, fusion is still `src/rrf.py`, and the reranker and both
        gates never see a vector at all.

        A store is accepted positionally by `__init__` as before, so a caller
        that already holds a `VectorIndex` - the tests and the service's fake
        pipeline do - keeps working without knowing this seam exists.
        """
        vector_index = open_vector_store(config)
        bm25_index = BM25Index.load(config)

        if len(vector_index) != len(bm25_index):
            raise RuntimeError(
                f"Index size mismatch: FAISS has {len(vector_index)} chunks, "
                f"BM25 has {len(bm25_index)}. Rebuild with build_index.py."
            )
        return cls(vector_index, bm25_index, config=config)

    # --------------------------------------------------------- single sources
    def retrieve_vector(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """Dense retrieval only. Scores are cosine similarities in [-1, 1]."""
        top_k = top_k or self.config.vector_top_k
        query_vector = self.embedding_model.encode_query(query)
        # `search_pairs` on a VectorStore, `search` on a bare VectorIndex.
        # Both return [(chunk, score)]; the shim exists so this line did not
        # have to change shape when the backend became selectable.
        searcher = getattr(self.vector_index, "search_pairs", None)
        hits = (
            searcher(query_vector, top_k)
            if searcher is not None
            else self.vector_index.search(query_vector, top_k)
        )
        return [
            RetrievedChunk(chunk=chunk, score=score, method="vector", vector_score=score)
            for chunk, score in hits
        ]

    def retrieve_bm25(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """Sparse retrieval only. Scores are unbounded BM25 scores."""
        top_k = top_k or self.config.bm25_top_k
        hits = self.bm25_index.search(query, top_k)
        return [
            RetrievedChunk(chunk=chunk, score=score, method="bm25", bm25_score=score)
            for chunk, score in hits
        ]

    # ---------------------------------------------------------------- hybrid
    def retrieve_hybrid(
        self,
        query: str,
        top_k: int | None = None,
        use_reranker: bool | None = None,
        vector_top_k: int | None = None,
        bm25_top_k: int | None = None,
        rerank_candidates: int | None = None,
        stage_timings: dict[str, float] | None = None,
    ) -> list[RetrievedChunk]:
        """Dense + sparse, fused with RRF, optionally cross-encoder reranked.

        Pipeline:
            1. Fetch vector_top_k dense candidates and bm25_top_k sparse ones.
            2. Fuse on rank with RRF (never on raw score - see rrf.py).
            3. Truncate to rerank_candidates. This cap exists because the
               cross-encoder scores one (query, chunk) pair at a time with a
               full transformer forward pass; it is roughly two orders of
               magnitude slower per candidate than the bi-encoder, so the
               candidate count is the dominant term in query latency.
            4. Optionally rerank, then return the final top_k.

        OPTIONAL STAGE TIMINGS. `stage_timings`, when a dict is passed, is
        filled with the wall time in milliseconds of each stage
        (`dense_ms`, `bm25_ms`, `rrf_ms`, `rerank_ms`). It defaults to None,
        in which case not even a timestamp is taken, so the default path is
        unchanged.

        It exists because the HTTP API reports per-stage latency and exports
        it as histograms, and the pipeline previously recorded only an
        aggregate `retrieval_ms` - which cannot answer "is the cross-encoder
        the bottleneck?", the question an operator actually has. The timings
        are purely OBSERVATIONAL: nothing in this method or anywhere else
        branches on them, so switching them on cannot change a ranking.
        `tests/service/test_additive_changes.py` asserts that results are
        identical with the sink present and absent.

        PER-CALL K OVERRIDES. `vector_top_k`, `bm25_top_k` and
        `rerank_candidates` default to None and fall back to the configured
        values, so every existing caller behaves exactly as before. They exist
        because the scale-up has to answer "would doubling the candidate pool
        recover the chunks a 4,000-document corpus pushed out of it?", and the
        honest way to answer that is to run both settings against the same
        loaded index in one process. Doing it through environment variables
        would mean two runs, two model loads, and no guarantee the two runs saw
        the same corpus.
        """
        top_k = top_k or self.config.final_top_k
        use_reranker = self.config.use_reranker if use_reranker is None else use_reranker
        vector_top_k = vector_top_k or self.config.vector_top_k
        bm25_top_k = bm25_top_k or self.config.bm25_top_k
        rerank_candidates = rerank_candidates or self.config.rerank_candidates

        clock = time.perf_counter if stage_timings is not None else None

        started = clock() if clock else 0.0
        vector_hits = self.retrieve_vector(query, vector_top_k)
        if stage_timings is not None:
            stage_timings["dense_ms"] = (clock() - started) * 1000.0

        started = clock() if clock else 0.0
        bm25_hits = self.retrieve_bm25(query, bm25_top_k)
        if stage_timings is not None:
            stage_timings["bm25_ms"] = (clock() - started) * 1000.0
        logger.info(
            "Retrieval stage counts: dense=%d bm25=%d (query=%r)",
            len(vector_hits), len(bm25_hits), query[:80],
        )

        fuse_started = clock() if clock else 0.0
        fused: list[FusedResult] = fuse(
            ranked_lists={
                "vector": [(hit.chunk, hit.score) for hit in vector_hits],
                "bm25": [(hit.chunk, hit.score) for hit in bm25_hits],
            },
            key_fn=lambda chunk: chunk.chunk_id,
            method=self.config.fusion_method,
            rrf_k=self.config.rrf_k,
            alpha=self.config.convex_alpha,
        )

        if stage_timings is not None:
            stage_timings["rrf_ms"] = (clock() - fuse_started) * 1000.0

        candidates = [
            RetrievedChunk(
                chunk=result.item,                       # type: ignore[arg-type]
                score=result.fused_score,
                method="hybrid",
                vector_score=result.raw_scores.get("vector"),
                bm25_score=result.raw_scores.get("bm25"),
                rrf_score=result.fused_score,
                ranks=dict(result.ranks),
            )
            for result in fused
        ]

        # How many chunks only one retriever found is the clearest signal that
        # the hybrid is earning its keep, so it is worth a log line.
        overlap = sum(1 for r in fused if len(r.ranks) > 1)
        logger.info(
            "%s fused %d unique chunks (%d found by both retrievers, rrf_k=%d, alpha=%.2f)",
            self.config.fusion_method.upper(), len(fused), overlap,
            self.config.rrf_k, self.config.convex_alpha,
        )

        if not use_reranker:
            logger.info("Reranker disabled; returning top %d fused.", top_k)
            return candidates[:top_k]

        # Cap what reaches the cross-encoder (step 3 above).
        capped = candidates[:rerank_candidates]
        rerank_started = clock() if clock else 0.0
        reranked = self._get_reranker().rerank(query, capped, top_k=top_k)
        if stage_timings is not None:
            stage_timings["rerank_ms"] = (clock() - rerank_started) * 1000.0
        logger.info(
            "Reranked %d candidates (cap=%d) -> returning top %d.",
            len(capped), rerank_candidates, len(reranked),
        )
        return reranked

    # -------------------------------------------------------------- reranker
    def _get_reranker(self):
        if self._reranker is None:
            from .reranker import get_reranker

            # Shared across retrievers so an experiment sweep loads the
            # cross-encoder once rather than once per configuration.
            self._reranker = get_reranker(self.config)
        return self._reranker

    # ------------------------------------------------------------------ misc
    def retrieve(self, query: str, method: str = "hybrid_rerank", top_k: int | None = None):
        """Dispatch by method name. Used by evaluate.py to run all four modes."""
        if method == "vector":
            return self.retrieve_vector(query, top_k or self.config.final_top_k)
        if method == "bm25":
            return self.retrieve_bm25(query, top_k or self.config.final_top_k)
        if method == "hybrid":
            return self.retrieve_hybrid(query, top_k, use_reranker=False)
        if method == "hybrid_rerank":
            return self.retrieve_hybrid(query, top_k, use_reranker=True)
        raise ValueError(
            f"Unknown retrieval method {method!r}. "
            "Expected one of: vector, bm25, hybrid, hybrid_rerank."
        )

    @property
    def chunk_count(self) -> int:
        return len(self.vector_index)
