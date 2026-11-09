"""
Parity: does QdrantStore return the same top-20 as FaissFlatStore?

    docker compose up -d qdrant
    python scripts/qdrant_sync.py --recreate
    python scripts/vector_backend_parity.py

300 queries, top-20, two measurements reported separately because they answer
different questions:

  EXACT-MATCH RATE  - the ordered top-20 chunk id lists are identical. This is
                      the strict test and the one that would let a backend be
                      swapped without re-measuring anything downstream.
  RECALL@20         - the fraction of FAISS's top-20 that Qdrant also returned,
                      ignoring order. This is the one that matters for THIS
                      pipeline, because what the vector stage hands on is a
                      candidate SET: RRF re-ranks it by fused rank and the
                      cross-encoder re-scores it from scratch, so a pair of
                      adjacent results swapping places inside the dense list
                      frequently changes nothing about the final answer.

Both are reported, and a difference between them is itself the finding: high
recall with low exact-match means the two backends disagree only about order
within near-ties.

WHERE THE QUERIES COME FROM. The 300 are drawn from the project's own question
sets - the hand-written regression set, the synthetic chunk-grounded set and
the unanswerable set - rather than generated. A random query vector would
sample the embedding space uniformly, which is not how this corpus is
searched; near-ties cluster differently for real questions, and near-ties are
exactly where two implementations are most likely to differ.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import CONFIG  # noqa: E402
from src.embeddings import EmbeddingModel  # noqa: E402
from src.vector_store import FaissFlatStore, QdrantStore, load_provenance  # noqa: E402

RESULTS = ROOT / "evaluation" / "results"
TOP_K = 20


def load_questions(limit: int) -> list[tuple[str, str]]:
    """(source, question) pairs from the project's own sets."""
    questions: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(source: str, text: object) -> None:
        if not isinstance(text, str):
            return
        cleaned = text.strip()
        if len(cleaned) < 8 or cleaned.lower() in seen:
            return
        seen.add(cleaned.lower())
        questions.append((source, cleaned))

    eval_set = ROOT / "evaluation" / "scale_eval_set.json"
    if eval_set.exists():
        payload = json.loads(eval_set.read_text(encoding="utf-8"))
        for set_name, rows in (payload.get("sets") or {}).items():
            if not isinstance(rows, list):
                continue
            for row in rows:
                if isinstance(row, dict):
                    add(set_name, row.get("question"))

    gate = RESULTS / "gate_recalibration.json"
    if gate.exists():
        payload = json.loads(gate.read_text(encoding="utf-8"))
        for key in ("answerable_rows", "unanswerable_rows"):
            for row in payload.get(key, []):
                add(key.replace("_rows", ""), row.get("question"))

    # The gate set alone yields 260 distinct questions, which is short of the
    # 300 the brief asks for. These add the rest from the project's other
    # question sets rather than padding with generated or random queries - a
    # random query vector samples the embedding space uniformly, which is not
    # how this corpus is searched, and near-ties are where two index
    # implementations are most likely to disagree.
    for filename, keys in (
        ("scale_regression.json", ("rows",)),
        ("scale_safety_review.json", ("rows",)),
        ("oncology_eval.json", ("rows", "results", "questions")),
        ("coverage_sweep.json", ("rows", "questions")),
        ("decomposition.json", ("rows", "cases")),
        ("domain_leakage.json", ("rows", "questions")),
    ):
        path = RESULTS / filename
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        label = filename.replace(".json", "")
        for key in keys:
            rows = payload.get(key)
            if not isinstance(rows, list):
                continue
            for row in rows:
                if isinstance(row, dict):
                    add(label, row.get("question"))

    for extra in (ROOT / "evaluation" / "oncology_eval_set.json",
                  ROOT / "evaluation" / "eval_dataset.json"):
        if not extra.exists():
            continue
        try:
            payload = json.loads(extra.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        candidates = payload if isinstance(payload, list) else []
        if isinstance(payload, dict):
            for value in payload.values():
                if isinstance(value, list):
                    candidates.extend(value)
        for row in candidates:
            if isinstance(row, dict):
                add(extra.stem, row.get("question"))

    # Deterministic sample, so a re-run compares the same 300 questions.
    random.Random(20261109).shuffle(questions)
    return questions[:limit]


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = max(0, min(len(ordered) - 1, round(fraction * (len(ordered) - 1))))
    return ordered[position]


def summarise(values: list[float]) -> dict[str, float]:
    if not values:
        return {}
    return {
        "n": len(values),
        "mean_ms": round(statistics.fmean(values), 2),
        "p50_ms": round(percentile(values, 0.50), 2),
        "p95_ms": round(percentile(values, 0.95), 2),
        "p99_ms": round(percentile(values, 0.99), 2),
        "max_ms": round(max(values), 2),
    }


def _equivalent_rankings(
    extended: list, qdrant_ids: list[str], k: int, tolerance: float = 1e-6
) -> dict:
    """Are two top-k lists equivalent up to score ties?

    `extended` is the FAISS result for k + margin, so the tie group that
    straddles the cut at k is visible. Returns whether the lists are
    equivalent, the sizes of any tie groups that straddle the cut (useful
    context - a size of 1 everywhere would mean ties cannot explain anything),
    and the chunks Qdrant returned that FAISS did not rank at all within the
    extended window, which are the only genuine disagreements.
    """
    # Group the extended FAISS results by score.
    groups: list[dict] = []
    for hit in extended:
        if groups and abs(groups[-1]["score"] - hit.score) <= tolerance:
            groups[-1]["ids"].append(hit.chunk.chunk_id)
        else:
            groups.append({"score": hit.score, "ids": [hit.chunk.chunk_id]})

    group_of: dict[str, int] = {}
    for index, group in enumerate(groups):
        for chunk_id in group["ids"]:
            group_of[chunk_id] = index

    faiss_top = [hit.chunk.chunk_id for hit in extended[:k]]

    from collections import Counter

    faiss_counts = Counter(group_of[chunk_id] for chunk_id in faiss_top)

    qdrant_counts: Counter[int] = Counter()
    disagreements: list[str] = []
    for chunk_id in qdrant_ids:
        index = group_of.get(chunk_id)
        if index is None:
            # Outside the extended FAISS window entirely: Qdrant ranked
            # something FAISS put below rank k+10. That is a real difference,
            # not a tie.
            disagreements.append(chunk_id)
        else:
            qdrant_counts[index] += 1

    straddling = [
        len(groups[index]["ids"])
        for index in faiss_counts
        if faiss_counts[index] != len(groups[index]["ids"])
    ]

    return {
        "equivalent": not disagreements and faiss_counts == qdrant_counts,
        "straddling_group_sizes": sorted(straddling, reverse=True)[:5],
        "disagreements": disagreements,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=int, default=300)
    parser.add_argument("--top-k", type=int, default=TOP_K)
    parser.add_argument(
        "--exact", action="store_true",
        help="Ask Qdrant for an exact scan instead of its HNSW graph. This is "
             "the control that separates APPROXIMATION from DISAGREEMENT: if "
             "parity is perfect with --exact and imperfect without it, the gap "
             "is the graph, not the implementation.",
    )
    args = parser.parse_args()

    print("=" * 104)
    print("  Vector backend parity: FaissFlatStore vs QdrantStore")
    print("=" * 104)

    questions = load_questions(args.queries)
    if len(questions) < args.queries:
        print(
            f"  NOTE: only {len(questions)} distinct questions available, "
            f"asked for {args.queries}. Every rate below is out of "
            f"{len(questions)}."
        )

    faiss_store = FaissFlatStore.load(CONFIG)
    provenance = load_provenance(CONFIG)
    qdrant_store = QdrantStore.load(CONFIG)
    qdrant_store.provenance = provenance
    qdrant_store.exact = args.exact

    if faiss_store.count() != qdrant_store.count():
        print(
            f"  ABORT: FAISS holds {faiss_store.count():,} vectors, Qdrant "
            f"holds {qdrant_store.count():,}. Run scripts/qdrant_sync.py."
        )
        return 1

    model = EmbeddingModel(CONFIG)
    # `.model` is the lazy loader property; there is no `.load()`.
    _ = model.model
    # Warm both paths; a first-call cost on either side would land entirely in
    # whichever backend happened to be measured first.
    warm = model.encode_query("warm up the encoder and both stores")
    faiss_store.search(warm, args.top_k)
    qdrant_store.search(warm, args.top_k)

    print(f"  vectors      : {faiss_store.count():,}")
    print(f"  queries      : {len(questions)}")
    print(f"  top-k        : {args.top_k}")
    print(f"  faiss version: {faiss_store.version}")
    print(f"  qdrant version: {qdrant_store.version}")
    print(f"  qdrant search : {'EXACT scan' if args.exact else 'HNSW (default)'}")
    print("-" * 104)

    rows: list[dict] = []
    faiss_latency: list[float] = []
    qdrant_latency: list[float] = []
    exact = 0
    recalls: list[float] = []
    score_deltas: list[float] = []

    for index, (source, question) in enumerate(questions, start=1):
        vector = model.encode_query(question)

        started = time.perf_counter()
        faiss_hits = faiss_store.search(vector, args.top_k)
        faiss_latency.append((time.perf_counter() - started) * 1000.0)

        started = time.perf_counter()
        qdrant_hits = qdrant_store.search(vector, args.top_k)
        qdrant_latency.append((time.perf_counter() - started) * 1000.0)

        faiss_ids = [hit.chunk.chunk_id for hit in faiss_hits]
        qdrant_ids = [hit.chunk.chunk_id for hit in qdrant_hits]

        is_exact = faiss_ids == qdrant_ids
        exact += 1 if is_exact else 0

        overlap = len(set(faiss_ids) & set(qdrant_ids))
        recall = overlap / len(faiss_ids) if faiss_ids else 1.0
        recalls.append(recall)

        # Score agreement on the chunks BOTH returned. Cosine from Qdrant
        # against inner product from FAISS on unit vectors: these should agree
        # to float32 precision, and a systematic gap would mean the collection
        # is not actually cosine.
        faiss_scores = {hit.chunk.chunk_id: hit.score for hit in faiss_hits}
        for hit in qdrant_hits:
            if hit.chunk.chunk_id in faiss_scores:
                score_deltas.append(abs(faiss_scores[hit.chunk.chunk_id] - hit.score))

        first_divergence = None
        for rank, (left, right) in enumerate(zip(faiss_ids, qdrant_ids, strict=False), start=1):
            if left != right:
                first_divergence = rank
                break

        # IS THE DIFFERENCE A TIE, OR A DISAGREEMENT?
        #
        # This is the distinction the whole parity measurement turns on, and
        # the first version of this check got it wrong, so the definition is
        # spelled out.
        #
        # Cosine scores come in TIE GROUPS: sets of chunks with the same score
        # to float32 precision. This corpus has large ones, because generic
        # drug labels from different manufacturers carry byte-identical
        # section text - three allopurinol labels produce one identical vector
        # and therefore one identical score. Within a tie group, ANY order is
        # correct, and which members a top-k cut includes is arbitrary when
        # the group straddles the cut.
        #
        # So two rankings are EQUIVALENT when, for every tie group, both lists
        # take the same NUMBER of chunks from that group, and every chunk they
        # take belongs to a group. Anything else is a real disagreement: one
        # backend preferred a lower-scoring chunk over a higher-scoring one.
        #
        # The first version only looked at the gap between rank k and k+1,
        # which explains a differing SET but says nothing about a differing
        # ORDER - and 75 of the 83 differences were same-set-different-order.
        # It classified those as unexplained.
        extended = faiss_store.search(vector, args.top_k + 10)
        equivalence = _equivalent_rankings(extended, qdrant_ids, args.top_k)

        rows.append(
            {
                "question": question,
                "source": source,
                "exact_match": is_exact,
                "overlap_at_k": overlap,
                "recall_at_k": round(recall, 4),
                "first_divergent_rank": first_divergence,
                "faiss_top1": faiss_ids[0] if faiss_ids else None,
                "qdrant_top1": qdrant_ids[0] if qdrant_ids else None,
                "top1_same": bool(faiss_ids and qdrant_ids and faiss_ids[0] == qdrant_ids[0]),
                "equivalent_up_to_ties": equivalence["equivalent"],
                "tie_group_sizes": equivalence["straddling_group_sizes"],
                "disagreements": equivalence["disagreements"],
            }
        )

        if index % 50 == 0:
            print(f"  {index}/{len(questions)} queries; exact so far {exact}")

    total = len(rows)
    exact_rate = exact / total if total else 0.0
    mean_recall = statistics.fmean(recalls) if recalls else 0.0
    top1_same = sum(1 for row in rows if row["top1_same"])
    divergences = [row["first_divergent_rank"] for row in rows if row["first_divergent_rank"]]

    print("-" * 104)
    print("  RESULT")
    print("-" * 104)
    print(f"  Exact ordered top-{args.top_k} match : {exact}/{total} "
          f"({exact_rate * 100:.2f}%)")
    print(f"  Mean recall@{args.top_k}              : {mean_recall:.4f}")
    print(f"  Same top-1                       : {top1_same}/{total} "
          f"({top1_same / max(total, 1) * 100:.2f}%)")
    print(f"  Queries with recall@{args.top_k} == 1.0  : "
          f"{sum(1 for r in recalls if r >= 1.0)}/{total}")
    if divergences:
        print(f"  First divergent rank (median)    : {statistics.median(divergences):.0f} "
              f"(min {min(divergences)}, max {max(divergences)})")
    if score_deltas:
        print(f"  Max |score difference| on shared chunks: {max(score_deltas):.2e}")
        print(f"  Mean |score difference|                 : "
              f"{statistics.fmean(score_deltas):.2e}")
    differing = [row for row in rows if not row["exact_match"]]
    tied = [row for row in differing if row["equivalent_up_to_ties"]]
    unexplained = [row for row in differing if not row["equivalent_up_to_ties"]]
    equivalent_total = total - len(unexplained)
    print()
    print(f"  Queries whose top-{args.top_k} differed         : {len(differing)}/{total}")
    print(f"    ...equivalent up to score ties     : {len(tied)}")
    print(f"    ...REAL disagreements              : {len(unexplained)}")
    print(f"  Equivalent-up-to-ties rate           : {equivalent_total}/{total} "
          f"({equivalent_total / max(total, 1) * 100:.2f}%)")
    if unexplained:
        print("    Real disagreements (a lower-scoring chunk was preferred):")
        for row in unexplained[:10]:
            print(f"      recall={row['recall_at_k']:.3f} "
                  f"firstdiv={row['first_divergent_rank']} "
                  f"{row['disagreements']}  {row['question'][:52]}")
    print()
    print("  Search latency (store only; the encoder is excluded and was warmed):")
    for label, values in (("faiss", faiss_latency), ("qdrant", qdrant_latency)):
        stats = summarise(values)
        print(f"    {label:7s} mean {stats['mean_ms']:>8.2f}  p50 {stats['p50_ms']:>8.2f}  "
              f"p95 {stats['p95_ms']:>8.2f}  p99 {stats['p99_ms']:>8.2f}")
    print("    NOTE: qdrant latency here includes HTTP round-trip to a local")
    print("    container; faiss is an in-process call. They are not a like-for-like")
    print("    comparison of index speed - scripts/vector_backend_benchmark.py")
    print("    separates that.")

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "vectors": faiss_store.count(),
        "queries": total,
        "top_k": args.top_k,
        "faiss_version": faiss_store.version,
        "qdrant_version": qdrant_store.version,
        "qdrant_url": qdrant_store.url,
        "qdrant_collection": qdrant_store.collection,
        "qdrant_exact_search": args.exact,
        "exact_match_count": exact,
        "exact_match_rate": round(exact_rate, 4),
        "mean_recall_at_k": round(mean_recall, 4),
        "perfect_recall_count": sum(1 for r in recalls if r >= 1.0),
        "same_top1_count": top1_same,
        "differing_count": len(differing),
        "differing_equivalent_up_to_ties": len(tied),
        "real_disagreements": len(unexplained),
        "equivalent_up_to_ties_rate": round(equivalent_total / max(total, 1), 4),
        "tie_note": (
            "A differing top-k is not necessarily a disagreement: when the "
            "chunks at rank k and k+1 hold the same cosine score, both "
            "orderings are correct and the tie-break is arbitrary in either "
            "backend. This corpus contains exact duplicate chunks - generic "
            "drug labels from different manufacturers carry byte-identical "
            "section text, so three allopurinol labels can share one score."
        ),
        "first_divergent_rank_median": (
            statistics.median(divergences) if divergences else None
        ),
        "max_abs_score_delta": max(score_deltas) if score_deltas else None,
        "mean_abs_score_delta": (
            statistics.fmean(score_deltas) if score_deltas else None
        ),
        "latency": {
            "faiss_in_process": summarise(faiss_latency),
            "qdrant_over_http": summarise(qdrant_latency),
            "note": (
                "Qdrant figures include a localhost HTTP round trip; FAISS is "
                "in-process. Index-only comparison is in vector_backend.json."
            ),
        },
        "rows": rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    name = (
        "vector_backend_parity_exact.json" if args.exact
        else "vector_backend_parity.json"
    )
    (RESULTS / name).write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    print()
    print(f"  wrote {RESULTS / name}")
    print("=" * 104)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
