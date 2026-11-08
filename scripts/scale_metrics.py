"""
Part 6 metrics: Recall@K, Precision@K, MRR and Hit Rate for the four retrieval
methods, with 95% confidence intervals and the sample size on every number.

    python scripts/scale_metrics.py
    python scripts/scale_metrics.py --k 5 --limit 200
    python scripts/scale_metrics.py --methods bm25 hybrid_rerank

Methods compared, exactly as at 24 documents so the two are comparable:
    bm25           keyword only (rank-bm25 over the same tokenizer)
    vector         dense only (MiniLM + FAISS exact inner product)
    hybrid         both, fused with RRF, no reranker
    hybrid_rerank  the full pipeline, cross-encoder reranked

TWO SETS, REPORTED SEPARATELY AND NEVER POOLED
----------------------------------------------
  (a) the hand-written regression questions, one per pre-scale document;
  (b) the synthetic chunk-grounded questions.

Pooling them would produce one headline number dominated by (b), which is 150+
questions against (a)'s 24 - and (b) is the weaker evidence of the two. So
every table reports them side by side with their own n, and the report says
which is which.

WHAT EVERY NUMBER MEANS HERE
----------------------------
Relevance is at DOCUMENT level, matching the pre-scale evaluation: a retrieval
is correct when it returns a chunk from a relevant document. Recall counts
DISTINCT relevant documents found, so three chunks from one correct document
is one document found.

Precision@K is a FLOOR on set (b), not an estimate. Each synthetic question has
exactly one ground-truth chunk, so a retrieval that returns four other chunks
that also answer the question scores 0.25. At 4,000 documents that happens
often. The number is still worth reporting because it is comparable BETWEEN
methods on identical questions; it is not worth reading as "the system is 25%
precise".

Intervals: Hit Rate and MRR-at-rank-1 are proportions and get Wilson score
intervals. Recall and Precision are means of per-question fractions and get a
normal interval on the mean, which is labelled differently in the output
because it is a different thing.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.coverage_sweep import ONCOLOGY_TEST_SET
from src.config import CONFIG, configure_stdout
from src.evaluation import (
    evaluate_question,
    format_interval,
    interval_for_mean,
    mean,
    wilson_interval,
)
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import get_logger, setup_logging
from src.measure import summarise_latencies

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

EVAL_SET = CONFIG.project_root / "evaluation" / "scale_eval_set.json"

METHODS = {
    "bm25": "BM25 only",
    "vector": "Vector only",
    "hybrid": "Hybrid (RRF)",
    "hybrid_rerank": "Hybrid + rerank",
}


def load_sets(limit: int) -> dict[str, list[dict]]:
    """The two graded sets, each as [{question, relevant, tier, cancer_type}]."""
    sets: dict[str, list[dict]] = {"regression": [], "chunk_grounded": []}

    for question, stem, tier in ONCOLOGY_TEST_SET:
        sets["regression"].append({
            "question": question,
            "relevant": {f"{tier}/{stem}"},
            "tier": tier,
            "cancer_type": None,
            "hand_written": True,
        })

    if EVAL_SET.exists():
        payload = json.loads(EVAL_SET.read_text(encoding="utf-8"))
        rows = payload.get("sets", {}).get("chunk_grounded", {}).get("questions", [])
        for row in rows:
            sets["chunk_grounded"].append({
                "question": row["question"],
                "relevant": {row["document_id"]},
                "chunk_id": row["chunk_id"],
                "tier": row["tier"],
                "cancer_type": row.get("cancer_type"),
                "model_confidence": row.get("model_confidence"),
                "hand_written": False,
            })
    else:
        logger.warning("No %s - run scripts/build_scale_evalset.py first.", EVAL_SET)

    if limit:
        sets["chunk_grounded"] = sets["chunk_grounded"][:limit]
    return sets


def run_method(
    retriever: HybridRetriever, questions: list[dict], method: str, k: int
) -> dict:
    """Score one method over one set, keeping per-question rows."""
    rows: list[dict] = []
    latencies: list[float] = []
    for index, entry in enumerate(questions, start=1):
        start = time.perf_counter()
        retrieved = retriever.retrieve(entry["question"], method=method, top_k=k)
        latencies.append(time.perf_counter() - start)
        scores = evaluate_question(retrieved, entry["relevant"], k)
        rows.append({
            "question": entry["question"],
            "tier": entry["tier"],
            "cancer_type": entry.get("cancer_type"),
            "relevant": sorted(entry["relevant"]),
            "top_document": retrieved[0].chunk.document_id if retrieved else None,
            **scores,
        })
        if index % 50 == 0 or index == len(questions):
            print(f"      {method}: {index}/{len(questions)}")

    hits = sum(1 for r in rows if r["hit"] > 0)
    rank_one = sum(1 for r in rows if r["mrr"] == 1.0)
    recalls = [r["recall"] for r in rows]
    precisions = [r["precision"] for r in rows]
    mrrs = [r["mrr"] for r in rows]

    hit_low, hit_high = wilson_interval(hits, len(rows))
    rank1_low, rank1_high = wilson_interval(rank_one, len(rows))
    recall_low, recall_high = interval_for_mean(recalls)
    precision_low, precision_high = interval_for_mean(precisions)
    mrr_low, mrr_high = interval_for_mean(mrrs)

    return {
        "method": method,
        "label": METHODS[method],
        "n": len(rows),
        "recall": round(mean(recalls), 4),
        "recall_ci": [round(recall_low, 4), round(recall_high, 4)],
        "precision": round(mean(precisions), 4),
        "precision_ci": [round(precision_low, 4), round(precision_high, 4)],
        "mrr": round(mean(mrrs), 4),
        "mrr_ci": [round(mrr_low, 4), round(mrr_high, 4)],
        "hit_rate": round(hits / len(rows), 4) if rows else 0.0,
        "hit_rate_ci": [round(hit_low, 4), round(hit_high, 4)],
        "hit_count": hits,
        "rank1_rate": round(rank_one / len(rows), 4) if rows else 0.0,
        "rank1_ci": [round(rank1_low, 4), round(rank1_high, 4)],
        "latency": summarise_latencies(latencies),
        "rows": rows,
    }


def breakdown(rows: list[dict], key: str) -> list[dict]:
    """Per-tier or per-cancer-type numbers, each with its own n."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row.get(key) or "(unlabelled)"].append(row)
    out = []
    for name, group in sorted(grouped.items(), key=lambda kv: -len(kv[1])):
        hits = sum(1 for r in group if r["hit"] > 0)
        low, high = wilson_interval(hits, len(group))
        recall_low, recall_high = interval_for_mean([r["recall"] for r in group])
        out.append({
            key: name,
            "n": len(group),
            "hit_rate": round(hits / len(group), 4),
            "hit_rate_ci": [round(low, 4), round(high, 4)],
            "recall": round(mean([r["recall"] for r in group]), 4),
            "recall_ci": [round(recall_low, 4), round(recall_high, 4)],
            "mrr": round(mean([r["mrr"] for r in group]), 4),
        })
    return out


def print_table(title: str, results: list[dict], k: int, note: str) -> None:
    print()
    print(f"  {title}")
    print(f"  {note}")
    print()
    header = (f"  {'METHOD':<18} {'N':>5} {'RECALL@K':>9} {'95% CI (mean)':>18} "
              f"{'PREC@K':>8} {'MRR':>7} {'HIT RATE':>9} {'95% CI (Wilson)':>18} "
              f"{'P95 ms':>8}")
    print(header)
    print("  " + "-" * (len(header) - 2))
    for row in results:
        print(f"  {row['label']:<18} {row['n']:>5} {row['recall']:>9.3f} "
              f"{format_interval(*row['recall_ci']):>18} "
              f"{row['precision']:>8.3f} {row['mrr']:>7.3f} "
              f"{row['hit_rate']:>9.3f} "
              f"{format_interval(*row['hit_rate_ci']):>18} "
              f"{row['latency']['p95_ms']:>8.0f}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Part 6 retrieval metrics at scale")
    parser.add_argument("--k", type=int, default=CONFIG.final_top_k)
    parser.add_argument("--limit", type=int, default=0,
                        help="cap the chunk-grounded set (0 = all)")
    parser.add_argument("--methods", nargs="*", default=list(METHODS))
    parser.add_argument("--json", default="evaluation/results/scale_metrics.json")
    args = parser.parse_args()

    sets = load_sets(args.limit)

    print("=" * 118)
    print("  DomainRAG - Part 6 retrieval metrics at 4,000+ documents")
    print("=" * 118)
    retriever = HybridRetriever.load(CONFIG)
    print(f"  Chunks in index  : {retriever.chunk_count:,}")
    print(f"  K                : {args.k}")
    print(f"  Set (a) regression     : {len(sets['regression'])} questions "
          f"(HAND-WRITTEN)")
    print(f"  Set (b) chunk-grounded : {len(sets['chunk_grounded'])} questions "
          f"(SYNTHETIC, LLM-GENERATED)")
    print("=" * 118)

    payload: dict = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "chunks_in_index": retriever.chunk_count,
        "k": args.k,
        "relevance_level": "document",
        "set_notes": {
            "regression": "Hand-written, one question per pre-scale document. "
                          "24 questions, so intervals are wide.",
            "chunk_grounded": "SYNTHETIC: LLM-generated, one question per "
                              "randomly sampled chunk, that chunk the only "
                              "ground truth. Precision@K is a FLOOR because "
                              "other chunks may also answer the question but "
                              "score as wrong. Favours lexical retrieval "
                              "because the question inherits the chunk's "
                              "vocabulary.",
        },
        "sets": {},
    }

    for set_name, questions in sets.items():
        if not questions:
            continue
        print()
        print(f"  Running set ({'a' if set_name == 'regression' else 'b'}): "
              f"{set_name} - {len(questions)} questions x {len(args.methods)} methods")
        results = []
        for method in args.methods:
            results.append(run_method(retriever, questions, method, args.k))

        note = payload["set_notes"][set_name]
        print_table(
            f"SET ({'A' if set_name == 'regression' else 'B'}) {set_name.upper()}"
            f"  -  n = {len(questions)}",
            results, args.k,
            ("HAND-WRITTEN QUESTIONS." if set_name == "regression"
             else "SYNTHETIC, LLM-GENERATED QUESTIONS. Precision is a floor."),
        )

        best = max(results, key=lambda r: r["hit_rate"])
        overlapping = [
            r["label"] for r in results
            if r is not best and r["hit_rate_ci"][1] >= best["hit_rate_ci"][0]
        ]
        print()
        print(f"    Best hit rate: {best['label']} at {best['hit_rate']:.3f} "
              f"{format_interval(*best['hit_rate_ci'])}")
        if overlapping:
            print(f"    NOT distinguishable from it at n={len(questions)} "
                  f"(overlapping 95% intervals): {', '.join(overlapping)}")
        else:
            print("    Every other method's interval falls below it.")

        full = next((r for r in results if r["method"] == "hybrid_rerank"), results[-1])
        tier_rows = breakdown(full["rows"], "tier")
        print()
        print(f"    PER-TIER ({full['label']})")
        print(f"      {'TIER':<24} {'N':>5} {'HIT RATE':>9} {'95% CI':>18} "
              f"{'RECALL':>8} {'MRR':>7}")
        print(f"      {'-' * 24} {'-' * 5} {'-' * 9} {'-' * 18} {'-' * 8} {'-' * 7}")
        for row in tier_rows:
            print(f"      {str(row['tier'])[:24]:<24} {row['n']:>5} "
                  f"{row['hit_rate']:>9.3f} "
                  f"{format_interval(*row['hit_rate_ci']):>18} "
                  f"{row['recall']:>8.3f} {row['mrr']:>7.3f}")

        cancer_rows = []
        if any(r.get("cancer_type") for r in full["rows"]):
            cancer_rows = breakdown(full["rows"], "cancer_type")
            print()
            print(f"    PER-CANCER-TYPE ({full['label']})")
            print(f"      {'CANCER TYPE':<24} {'N':>5} {'HIT RATE':>9} {'95% CI':>18} "
                  f"{'RECALL':>8} {'MRR':>7}")
            print(f"      {'-' * 24} {'-' * 5} {'-' * 9} {'-' * 18} {'-' * 8} {'-' * 7}")
            for row in cancer_rows:
                print(f"      {str(row['cancer_type'])[:24]:<24} {row['n']:>5} "
                      f"{row['hit_rate']:>9.3f} "
                      f"{format_interval(*row['hit_rate_ci']):>18} "
                      f"{row['recall']:>8.3f} {row['mrr']:>7.3f}")

        payload["sets"][set_name] = {
            "n": len(questions),
            "note": note,
            "hand_written": set_name == "regression",
            "methods": [
                {k: v for k, v in r.items() if k != "rows"} for r in results
            ],
            "per_tier": tier_rows,
            "per_cancer_type": cancer_rows,
            "best_method": best["method"],
            "methods_not_distinguishable_from_best": overlapping,
            "per_question": {r["method"]: r["rows"] for r in results},
        }

    out = Path(args.json)
    if not out.is_absolute():
        out = CONFIG.project_root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print()
    print("=" * 118)
    print(f"  Written: {out}")
    print("=" * 118)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
