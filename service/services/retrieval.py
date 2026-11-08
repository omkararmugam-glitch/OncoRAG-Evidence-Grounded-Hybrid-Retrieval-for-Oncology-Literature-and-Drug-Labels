"""
The retrieval-only service behind POST /retrieve.

This endpoint is the project's core demonstration, so it gets its own adapter
rather than being a reduced `/query`. Three things make it different:

  NO LLM CALL, EVER. Not "an LLM call that is skipped when unavailable" - the
  code path does not reach a provider. That makes `/retrieve` free, fast and
  unaffected by quota, which is what allows the Compare page to run four
  methods on every question without spending anything.

  FOUR METHODS OVER ONE QUESTION. `method="all"` runs bm25, vector, hybrid
  and hybrid+rerank over the same question and reports each chunk's rank under
  each. That table is the project's central evidence: it is how "the hybrid
  earns its keep" stops being an assertion.

  PER-STAGE TIMINGS COME FROM DRIVING THE STAGES. For a single method the
  service passes the optional `stage_timings` sink; for `all` it times each
  method's whole call. Either way the numbers are measured here rather than
  estimated.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from ..core.logging import get_logger
from ..schemas.query import (
    MethodResult,
    RankMovement,
    RetrievalMethod,
    RetrieveResponse,
)
from .answer import retrieved_item

logger = get_logger(__name__)

METHOD_LABELS: dict[str, str] = {
    "bm25": "BM25 only",
    "vector": "Vector only",
    "hybrid": "Hybrid (RRF)",
    "hybrid_rerank": "Hybrid + rerank",
}

ALL_METHODS: tuple[RetrievalMethod, ...] = (
    "bm25",
    "vector",
    "hybrid",
    "hybrid_rerank",
)


def run_retrieval(
    *,
    retriever: Any,
    question: str,
    method: str,
    top_k: int | None,
    index_version: str,
    request_id: str,
) -> RetrieveResponse:
    """Run one or all methods and build the response."""
    from src.config import CONFIG

    requested = ALL_METHODS if method == "all" else (method,)
    limit = top_k or CONFIG.final_top_k

    results: list[MethodResult] = []
    timings: dict[str, float] = {}

    for name in requested:
        started = time.perf_counter()
        stage_timings: dict[str, float] = {}
        if name == "hybrid_rerank":
            # The only path that can report per-stage numbers, because it is
            # the only one that runs every stage.
            items = retriever.retrieve_hybrid(
                question, limit, use_reranker=True, stage_timings=stage_timings
            )
        elif name == "hybrid":
            items = retriever.retrieve_hybrid(
                question, limit, use_reranker=False, stage_timings=stage_timings
            )
        else:
            items = retriever.retrieve(question, method=name, top_k=limit)
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        results.append(
            MethodResult(
                method=name,  # type: ignore[arg-type]
                label=METHOD_LABELS[name],
                items=[retrieved_item(item, rank) for rank, item in enumerate(items, start=1)],
                latency_ms=round(elapsed_ms, 2),
            )
        )
        timings[f"{name}_ms"] = round(elapsed_ms, 2)
        for stage, value in stage_timings.items():
            # Prefixed with the method, because `all` runs hybrid twice (with
            # and without the reranker) and an unprefixed `dense_ms` would
            # silently overwrite.
            timings[f"{name}_{stage}"] = round(value, 2)

    timings["total_ms"] = round(sum(timings[f"{n}_ms"] for n in requested), 2)

    movement = _rank_movement(results) if method == "all" else []

    return RetrieveResponse(
        question=question,
        methods=results,
        rank_movement=movement,
        timings_ms=timings,
        index_version=index_version,
        request_id=request_id,
        generated_at=datetime.now(UTC),
    )


def _rank_movement(results: list[MethodResult]) -> list[RankMovement]:
    """One row per chunk returned by any method, with its rank under each.

    `null` for a method means that method did NOT return the chunk in its
    top-k - which is the most interesting cell in the table, and the reason
    this is built from a union rather than an intersection. An intersection
    would quietly drop exactly the chunks that discriminate between methods.

    Ordering is by the best (lowest) rank any method gave the chunk, so the
    rows the reader cares about are at the top; ties break on chunk id so the
    table is stable between identical requests.
    """
    ranks: dict[str, dict[str, int | None]] = {}
    chunks: dict[str, Any] = {}

    for result in results:
        for item in result.items:
            chunk_id = item.chunk.chunk_id
            chunks.setdefault(chunk_id, item.chunk)
            ranks.setdefault(chunk_id, {})[result.method] = item.rank

    methods = [result.method for result in results]
    rows: list[RankMovement] = []
    for chunk_id, chunk in chunks.items():
        per_method: dict[str, int | None] = {
            str(name): ranks[chunk_id].get(name) for name in methods
        }
        present = {k: v for k, v in per_method.items() if v is not None}
        best = min(present, key=lambda name: present[name]) if present else None
        rows.append(RankMovement(chunk=chunk, ranks=per_method, best_method=best))

    def sort_key(row: RankMovement) -> tuple[int, str]:
        present = [r for r in row.ranks.values() if r is not None]
        return (min(present) if present else 10_000, row.chunk.chunk_id)

    rows.sort(key=sort_key)
    return rows
