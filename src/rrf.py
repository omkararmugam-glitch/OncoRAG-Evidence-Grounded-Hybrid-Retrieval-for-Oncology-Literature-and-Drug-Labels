"""
Reciprocal Rank Fusion (RRF) - implemented by hand, no library.

WHY RANKS AND NOT SCORES
------------------------
The obvious way to combine two retrievers is to add their scores. It does not
work, because the two scores are not measured in the same units:

  * Cosine similarity from the FAISS IndexFlatIP is bounded in [-1, 1]. A good
    match is around 0.6-0.8, and the spread between rank 1 and rank 10 might be
    only 0.05.

  * BM25 is an unbounded positive score derived from term frequency, inverse
    document frequency and document length. Its absolute magnitude depends on
    corpus statistics: the same query on the same documents produces different
    numbers if you add 100 more documents. A good match might score 3.0, or
    18.0, depending entirely on how rare the query terms happen to be.

Adding 0.72 to 14.3 is therefore meaningless arithmetic - the BM25 term
dominates purely because of scale, and the dense retriever effectively stops
contributing. Min-max normalizing each list first is the usual patch, but it is
fragile: it is dominated by outliers, and it changes with the size of the
candidate list you happen to normalize over.

RRF sidesteps the problem entirely by throwing away the scores and keeping only
the ORDER, which is the part both retrievers agree on the meaning of:

    RRF(d) = sum over each ranked list L of  1 / (k + rank_L(d))

with rank starting at 1 for the top result. A document ranked 1st contributes
1/61 with k=60; ranked 2nd, 1/62; and so on. Two properties follow, and they are
what make RRF work so well in practice:

  * Consensus beats intensity. A document that both retrievers place 3rd
    (2/63 = 0.0317) outranks one that BM25 loves at rank 1 but the vector
    retriever never returned at all (1/61 = 0.0164). That is exactly the
    behaviour you want from a hybrid.

  * Diminishing returns down the list. The gap between rank 1 and rank 2 is
    tiny compared with score-based fusion, so a single retriever cannot bully
    the merged ordering with one over-confident hit.

k (rrf_k, default 60, from Cormack et al. 2009) is a smoothing constant. Small k
sharply favours top ranks; large k flattens the curve and lets consensus across
many lists matter more.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Hashable, Sequence, TypeVar

T = TypeVar("T")


@dataclass
class FusedResult:
    """One item after fusion, with the per-list ranks that produced its score."""

    key: Hashable
    item: object
    # The fused score under whichever fusion method produced it.
    fused_score: float
    fusion_method: str = "rrf"
    # {"vector": 3, "bm25": 1} - the 1-based rank in each list that contained it.
    ranks: dict[str, int] = field(default_factory=dict)
    # Original per-retriever scores, carried through for display/debugging only.
    raw_scores: dict[str, float] = field(default_factory=dict)
    # Per-list min-max normalized scores. Populated by convex fusion only;
    # RRF never looks at score magnitudes at all.
    normalized_scores: dict[str, float] = field(default_factory=dict)

    @property
    def rrf_score(self) -> float:
        """Backwards-compatible alias.

        Kept so callers and tests written against the RRF-only version keep
        working. Reads the fused score regardless of which method produced it.
        """
        return self.fused_score

    @property
    def retriever_count(self) -> int:
        """How many of the input lists returned this item."""
        return len(self.ranks)


def reciprocal_rank_fusion(
    ranked_lists: dict[str, Sequence[tuple[T, float]]],
    key_fn,
    rrf_k: int = 60,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Fuse several ranked lists into one ordering.

    Args:
        ranked_lists: {retriever_name: [(item, score), ...]} with each list
            already sorted best-first. Scores are kept only for reporting; they
            play no part in the fusion arithmetic.
        key_fn: item -> hashable identity, used to recognise the same item
            appearing in more than one list (here: the chunk_id).
        rrf_k: the smoothing constant k in 1 / (k + rank).
        top_k: truncate the fused output. None returns everything.

    Returns:
        FusedResults sorted by descending RRF score.
    """
    accumulator: dict[Hashable, FusedResult] = {}

    for retriever_name, results in ranked_lists.items():
        for position, (item, score) in enumerate(results):
            rank = position + 1  # RRF ranks are 1-based; rank 0 would inflate 1/k

            key = key_fn(item)
            if key not in accumulator:
                accumulator[key] = FusedResult(
                    key=key, item=item, fused_score=0.0, fusion_method="rrf"
                )

            entry = accumulator[key]
            # The whole of RRF is this one line: contribute 1/(k + rank), never
            # the raw score.
            entry.fused_score += 1.0 / (rrf_k + rank)
            entry.ranks[retriever_name] = rank
            entry.raw_scores[retriever_name] = float(score)

    fused = sorted(
        accumulator.values(),
        # Tie-break on retriever_count so that when two items have identical RRF
        # scores, the one both retrievers found wins. Deterministic ordering
        # matters for reproducible evaluation runs.
        key=lambda r: (r.fused_score, r.retriever_count),
        reverse=True,
    )
    return fused[:top_k] if top_k is not None else fused


# ---------------------------------------------------------------------------
# Alternative fusion: weighted convex combination of min-max normalized scores
# ---------------------------------------------------------------------------
def _min_max_normalize(scores: list[float]) -> list[float]:
    """Scale a list of scores to [0, 1].

    When every score is identical the range is zero and the usual formula
    divides by zero. Those items are all equally good within that list, so they
    all get 1.0 - giving them 0.0 instead would silently discard a retriever
    whose results happened to be tied.
    """
    if not scores:
        return []
    lo, hi = min(scores), max(scores)
    if hi - lo < 1e-12:
        return [1.0] * len(scores)
    return [(s - lo) / (hi - lo) for s in scores]


def convex_combination(
    ranked_lists: dict[str, Sequence[tuple[T, float]]],
    key_fn,
    alpha: float = 0.5,
    dense_key: str = "vector",
    top_k: int | None = None,
) -> list[FusedResult]:
    """Fuse by weighted sum of min-max normalized scores.

        final = alpha * norm(dense) + (1 - alpha) * norm(sparse)

    This is the score-based alternative RRF was chosen over, implemented here so
    the choice can be *measured* rather than asserted. Normalizing each list to
    [0, 1] first does fix the raw incomparability of cosine similarity and BM25,
    so this is a legitimate method, not a straw man - it is what many production
    hybrid systems use, and `alpha` gives explicit control over the balance that
    RRF decides implicitly.

    Its two known weaknesses are worth stating, because they are exactly what
    the sweep in scripts/run_fusion_experiments.py measures:

      1. OUTLIER SENSITIVITY. Min-max is defined by the single best and single
         worst score in the list. One anomalous top hit compresses every other
         item toward 0, changing the fused ordering without any document having
         changed.

      2. CANDIDATE-SET DEPENDENCE. The normalization is computed over whatever
         candidates were retrieved, so the same document gets a different
         normalized score when top_k changes. RRF has no such dependence -
         rank 3 is rank 3 regardless of how deep the list goes.

    An item missing from one list contributes 0 for that list, which is the
    natural reading: that retriever did not consider it a candidate at all.

    Args:
        alpha: weight on the dense retriever. 1.0 = dense only, 0.0 = sparse
            only, 0.5 = equal weighting.
        dense_key: which entry in `ranked_lists` is the dense retriever.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError(f"alpha must be in [0, 1], got {alpha}")

    accumulator: dict[Hashable, FusedResult] = {}

    for retriever_name, results in ranked_lists.items():
        weight = alpha if retriever_name == dense_key else (1.0 - alpha)
        normalized = _min_max_normalize([float(score) for _item, score in results])

        for position, ((item, score), norm) in enumerate(zip(results, normalized)):
            key = key_fn(item)
            if key not in accumulator:
                accumulator[key] = FusedResult(
                    key=key, item=item, fused_score=0.0, fusion_method="convex"
                )

            entry = accumulator[key]
            entry.fused_score += weight * norm
            entry.ranks[retriever_name] = position + 1
            entry.raw_scores[retriever_name] = float(score)
            entry.normalized_scores[retriever_name] = norm

    fused = sorted(
        accumulator.values(),
        key=lambda r: (r.fused_score, r.retriever_count),
        reverse=True,
    )
    return fused[:top_k] if top_k is not None else fused


def fuse(
    ranked_lists: dict[str, Sequence[tuple[T, float]]],
    key_fn,
    method: str = "rrf",
    rrf_k: int = 60,
    alpha: float = 0.5,
    top_k: int | None = None,
) -> list[FusedResult]:
    """Dispatch to the configured fusion method.

    Single entry point so the retriever does not branch on method name.
    """
    method = (method or "rrf").strip().lower()
    if method == "rrf":
        return reciprocal_rank_fusion(ranked_lists, key_fn, rrf_k=rrf_k, top_k=top_k)
    if method == "convex":
        return convex_combination(ranked_lists, key_fn, alpha=alpha, top_k=top_k)
    raise ValueError(
        f"Unknown fusion method {method!r}. Expected 'rrf' or 'convex'."
    )
