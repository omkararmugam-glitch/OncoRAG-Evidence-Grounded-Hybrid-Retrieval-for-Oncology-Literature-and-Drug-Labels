"""
Part 3: per-stage query latency at scale, with the pre-scale numbers alongside.

    python scripts/scale_latency.py
    python scripts/scale_latency.py --queries 150
    python scripts/scale_latency.py --with-generation 5

Measures, over at least 100 queries, the wall time of each retrieval stage
separately:

    dense     embed the query + FAISS exact inner-product search
    bm25      tokenize + rank-bm25 scoring over every chunk
    rrf       fusion of the two ranked lists
    rerank    cross-encoder over the capped candidate pool
    total     the four together, which is what a user waits for before the
              model starts writing

TARGET: p95 of `total` under 1.5 s, EXCLUDING the LLM. Generation is measured
separately on a handful of queries because it is dominated by a remote
service's queue and is not a property of this code.

WHY STAGES ARE TIMED SEPARATELY RATHER THAN JUST THE TOTAL
----------------------------------------------------------
The four stages scale differently with corpus size, and the fix for each is
different:

  dense   - FAISS IndexFlatIP is EXACT, so it is O(chunks) per query. It is
            also vectorised and cache-friendly, so the constant is tiny.
  bm25    - rank-bm25's BM25Okapi.get_scores builds a score array over the
            whole corpus per query term, in Python-level numpy per term. This
            is the stage most likely to degrade, and the brief names a
            drop-in replacement (bm25s) to evaluate if it does.
  rrf     - operates on two lists of at most ~20 items each. Independent of
            corpus size by construction.
  rerank  - a transformer forward pass per candidate. Depends on
            rerank_candidates, NOT on corpus size. At 4,000 documents it is
            the same cost it was at 24.

Reporting one total would hide which of those moved, and therefore which
lever to pull. If BM25 is the problem, the script says so and prints the
bm25s comparison command; it does not switch anything on its own.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.coverage_sweep import ONCOLOGY_TEST_SET
from src.config import CONFIG, configure_stdout
from src.logging_config import get_logger, setup_logging
from src.measure import rss_mb, summarise_latencies
from src.rrf import fuse

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

EVAL_SET = CONFIG.project_root / "evaluation" / "scale_eval_set.json"
BASELINE_BUILD = CONFIG.project_root / "evaluation" / "baseline_small"

# Extra query shapes so the sample is not all short keyword questions: a
# cross-encoder's cost per candidate is roughly linear in query length, and a
# latency figure measured only on six-word questions understates the long ones.
SYNTHETIC_QUERIES: list[str] = [
    "stage",
    "HER2",
    "What is chemotherapy?",
    "How is colon cancer staged?",
    "What are the contraindications of trastuzumab in patients with cardiac dysfunction?",
    "Stage II HER2-positive breast cancer with no prior chemotherapy - what does the "
    "documentation say about treatment approaches, and which biomarkers matter?",
    "What eligibility criteria do registered trials list for previously treated "
    "metastatic pancreatic adenocarcinoma, and what outcome measures do they use?",
    "What do open-access studies report about immune-related adverse events with "
    "checkpoint inhibitors in older adults with renal cell carcinoma, including any "
    "stated limitations of those studies?",
]


def load_queries(target: int) -> list[str]:
    """Real evaluation queries first, then synthetic shapes, then repeats.

    Repeating is stated rather than hidden: a cached-nothing pipeline gives the
    same latency for a repeated query, so repeats pad the SAMPLE SIZE without
    adding query diversity. They are only used when the evaluation sets cannot
    supply `target` distinct queries.
    """
    queries: list[str] = [question for question, _stem, _tier in ONCOLOGY_TEST_SET]
    queries += SYNTHETIC_QUERIES

    if EVAL_SET.exists():
        payload = json.loads(EVAL_SET.read_text(encoding="utf-8"))
        sets = payload.get("sets", {})
        queries += [
            row["question"]
            for row in sets.get("chunk_grounded", {}).get("questions", [])
        ]
        queries += [
            row["question"]
            for row in sets.get("unanswerable", {}).get("questions", [])
        ]
        queries += [
            row["question"]
            for row in sets.get("multi_factor", {}).get("questions", [])
        ]

    distinct = list(dict.fromkeys(q for q in queries if q and q.strip()))
    if len(distinct) >= target:
        return distinct[:target]
    padded = list(distinct)
    index = 0
    while len(padded) < target:
        padded.append(distinct[index % len(distinct)])
        index += 1
    return padded


def time_stages(retriever, query: str) -> dict[str, float]:
    """One query through each stage, timed individually."""
    timings: dict[str, float] = {}

    start = time.perf_counter()
    query_vector = retriever.embedding_model.encode_query(query)
    timings["embed_query"] = time.perf_counter() - start

    start = time.perf_counter()
    dense_hits = retriever.vector_index.search(query_vector, CONFIG.vector_top_k)
    timings["faiss_search"] = time.perf_counter() - start
    timings["dense"] = timings["embed_query"] + timings["faiss_search"]

    start = time.perf_counter()
    sparse_hits = retriever.bm25_index.search(query, CONFIG.bm25_top_k)
    timings["bm25"] = time.perf_counter() - start

    start = time.perf_counter()
    fused = fuse(
        ranked_lists={
            "vector": [(chunk, score) for chunk, score in dense_hits],
            "bm25": [(chunk, score) for chunk, score in sparse_hits],
        },
        key_fn=lambda chunk: chunk.chunk_id,
        method=CONFIG.fusion_method,
        rrf_k=CONFIG.rrf_k,
        alpha=CONFIG.convex_alpha,
    )
    timings["rrf"] = time.perf_counter() - start

    from src.hybrid_retrieval import RetrievedChunk

    candidates = [
        RetrievedChunk(chunk=result.item, score=result.fused_score, method="hybrid")
        for result in fused
    ][: CONFIG.rerank_candidates]

    start = time.perf_counter()
    retriever._get_reranker().rerank(query, candidates, top_k=CONFIG.final_top_k)
    timings["rerank"] = time.perf_counter() - start

    timings["total_retrieval"] = (
        timings["dense"] + timings["bm25"] + timings["rrf"] + timings["rerank"]
    )
    return timings


def compare_bm25s(retriever, queries: list[str], sample: int) -> dict:
    """Evaluate bm25s as a drop-in, BEHIND THE SAME TOKENIZER.

    Only run when rank-bm25 misses the latency target. Two things are checked
    before any switch could be justified:

      1. SPEED, on the same queries, same corpus, same tokenizer.
      2. AGREEMENT. bm25s implements Lucene's BM25 variant by default while
         rank-bm25's BM25Okapi implements the Okapi variant, so the SCORES are
         not expected to match. What matters is whether the RANKING matches:
         the top-k chunk ids, in order, on a sample of queries. A faster
         retriever that returns different documents is not a drop-in
         replacement, it is a different system, and swapping it in would
         invalidate every retrieval number measured before it.
    """
    try:
        import bm25s
    except ImportError:
        return {"available": False,
                "note": "bm25s is not installed; `pip install bm25s` to evaluate it."}

    from src.bm25_index import tokenize

    corpus_tokens = retriever.bm25_index.tokenized_corpus
    chunks = retriever.bm25_index.chunks

    start = time.perf_counter()
    engine = bm25s.BM25()
    engine.index(corpus_tokens)
    build_seconds = time.perf_counter() - start

    sampled = queries[:sample]
    rank_bm25_times: list[float] = []
    bm25s_times: list[float] = []
    agreements: list[dict] = []

    for query in sampled:
        start = time.perf_counter()
        old_hits = retriever.bm25_index.search(query, CONFIG.bm25_top_k)
        rank_bm25_times.append(time.perf_counter() - start)

        tokens = tokenize(query)
        start = time.perf_counter()
        if tokens:
            indices, _scores = engine.retrieve(
                [tokens], k=min(CONFIG.bm25_top_k, len(corpus_tokens))
            )
            new_ids = [chunks[int(i)].chunk_id for i in indices[0]]
        else:
            new_ids = []
        bm25s_times.append(time.perf_counter() - start)

        old_ids = [chunk.chunk_id for chunk, _score in old_hits]
        overlap = len(set(old_ids) & set(new_ids))
        agreements.append({
            "query": query[:70],
            "identical_order": old_ids == new_ids,
            "top1_same": bool(old_ids and new_ids and old_ids[0] == new_ids[0]),
            "overlap_at_k": overlap,
            "k": len(old_ids),
        })

    identical = sum(1 for a in agreements if a["identical_order"])
    top1 = sum(1 for a in agreements if a["top1_same"])
    mean_overlap = (
        sum(a["overlap_at_k"] for a in agreements) / max(len(agreements), 1)
    )
    return {
        "available": True,
        "tokenizer": "src.bm25_index.tokenize (identical for both)",
        "index_build_seconds": round(build_seconds, 2),
        "sample_size": len(sampled),
        "rank_bm25_latency": summarise_latencies(rank_bm25_times),
        "bm25s_latency": summarise_latencies(bm25s_times),
        "identical_ranking_count": identical,
        "same_top1_count": top1,
        "mean_overlap_at_k": round(mean_overlap, 2),
        "agreements": agreements[:20],
        "switch_justified": identical == len(agreements),
        "note": ("bm25s defaults to the Lucene BM25 variant and rank-bm25 to "
                 "Okapi, so scores differ by design; only ranking agreement "
                 "can justify a swap."),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Part 3 query latency at scale")
    parser.add_argument("--queries", type=int, default=120,
                        help="queries to time (minimum 100 per the brief)")
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--target-p95", type=float, default=1.5,
                        help="p95 retrieval latency target in seconds")
    parser.add_argument("--with-generation", type=int, default=0,
                        help="also time N end-to-end answers (LLM calls)")
    parser.add_argument("--bm25s-sample", type=int, default=25)
    parser.add_argument("--force-bm25s", action="store_true",
                        help="run the bm25s comparison even if BM25 is fast")
    parser.add_argument("--json", default="evaluation/results/scale_latency.json")
    args = parser.parse_args()

    from src.hybrid_retrieval import HybridRetriever

    print("=" * 112)
    print("  DomainRAG - Part 3 query latency at scale")
    print("=" * 112)
    rss_before_load = rss_mb()
    retriever = HybridRetriever.load(CONFIG)
    rss_after_load = rss_mb()

    queries = load_queries(args.queries)
    distinct = len(set(queries))
    print(f"  Chunks in index   : {retriever.chunk_count:,}")
    print(f"  Queries           : {len(queries)} ({distinct} distinct)")
    print(f"  vector_top_k {CONFIG.vector_top_k}, bm25_top_k {CONFIG.bm25_top_k}, "
          f"rerank_candidates {CONFIG.rerank_candidates}, final_top_k {CONFIG.final_top_k}")
    print(f"  RSS after loading indexes: {rss_after_load:.0f}M "
          f"(was {rss_before_load:.0f}M before)")
    print("=" * 112)

    print(f"\n  Warming up ({args.warmup} queries; loads both transformers) ...")
    for query in queries[:args.warmup]:
        time_stages(retriever, query)
    rss_after_warmup = rss_mb()
    print(f"  RSS after model load: {rss_after_warmup:.0f}M")

    print(f"\n  Timing {len(queries)} queries ...")
    stage_names = ["embed_query", "faiss_search", "dense", "bm25", "rrf",
                   "rerank", "total_retrieval"]
    samples: dict[str, list[float]] = {name: [] for name in stage_names}
    peak_rss = rss_after_warmup
    for index, query in enumerate(queries, start=1):
        timings = time_stages(retriever, query)
        for name in stage_names:
            samples[name].append(timings[name])
        peak_rss = max(peak_rss, rss_mb())
        if index % 25 == 0 or index == len(queries):
            print(f"    {index}/{len(queries)}")

    summaries = {name: summarise_latencies(values) for name, values in samples.items()}

    print()
    print("  PER-STAGE QUERY LATENCY")
    print()
    print(f"  {'STAGE':<18} {'N':>5} {'MEAN':>9} {'P50':>9} {'P95':>9} {'P99':>9} "
          f"{'MAX':>9} {'% OF TOTAL':>11}")
    print(f"  {'-' * 18} {'-' * 5} {'-' * 9} {'-' * 9} {'-' * 9} {'-' * 9} "
          f"{'-' * 9} {'-' * 11}")
    total_mean = summaries["total_retrieval"]["mean_ms"] or 1.0
    for name in stage_names:
        summary = summaries[name]
        share = ("" if name == "total_retrieval"
                 else f"{100 * summary['mean_ms'] / total_mean:>10.1f}%")
        label = name if name != "total_retrieval" else "TOTAL (retrieval)"
        print(f"  {label:<18} {summary['n']:>5} {summary['mean_ms']:>8.1f}m "
              f"{summary['p50_ms']:>8.1f}m {summary['p95_ms']:>8.1f}m "
              f"{summary['p99_ms']:>8.1f}m {summary['max_ms']:>8.1f}m {share:>11}")

    p95_seconds = summaries["total_retrieval"]["p95_ms"] / 1000.0
    met = p95_seconds <= args.target_p95
    print()
    print(f"  TARGET: p95 retrieval latency <= {args.target_p95:.2f}s  ->  "
          f"measured {p95_seconds:.3f}s  [{'MET' if met else 'MISSED'}]")

    slowest = max(
        (n for n in ("dense", "bm25", "rerank")),
        key=lambda n: summaries[n]["mean_ms"],
    )
    print(f"  Slowest stage: {slowest} "
          f"({summaries[slowest]['mean_ms']:.0f} ms mean, "
          f"{100 * summaries[slowest]['mean_ms'] / total_mean:.0f}% of total)")

    bm25_p95 = summaries["bm25"]["p95_ms"] / 1000.0
    bm25s_result: dict = {}
    if args.force_bm25s or not met or bm25_p95 > args.target_p95 * 0.5:
        reason = ("forced by --force-bm25s" if args.force_bm25s else
                  "BM25 is a large share of a missed target" if not met else
                  "BM25 alone exceeds half the latency budget")
        print()
        print(f"  Evaluating bm25s as a drop-in ({reason}) ...")
        bm25s_result = compare_bm25s(retriever, queries, args.bm25s_sample)
        if bm25s_result.get("available"):
            old = bm25s_result["rank_bm25_latency"]
            new = bm25s_result["bm25s_latency"]
            print(f"    rank-bm25 : mean {old['mean_ms']:.1f} ms, "
                  f"p95 {old['p95_ms']:.1f} ms")
            print(f"    bm25s     : mean {new['mean_ms']:.1f} ms, "
                  f"p95 {new['p95_ms']:.1f} ms  "
                  f"(index build {bm25s_result['index_build_seconds']}s)")
            print(f"    identical top-k ORDER on "
                  f"{bm25s_result['identical_ranking_count']}/"
                  f"{bm25s_result['sample_size']} sampled queries; "
                  f"same top-1 on {bm25s_result['same_top1_count']}; "
                  f"mean overlap@k {bm25s_result['mean_overlap_at_k']}")
            print(f"    SWITCH JUSTIFIED: {bm25s_result['switch_justified']} "
                  f"- {bm25s_result['note']}")
        else:
            print(f"    {bm25s_result.get('note')}")
    else:
        print()
        print(f"  BM25 p95 is {bm25_p95 * 1000:.0f} ms, well inside the budget - "
              f"the bm25s evaluation the brief describes is NOT triggered. "
              f"Run with --force-bm25s to measure it anyway.")

    faiss_note = {
        "index_type": "IndexFlatIP (exact, brute force)",
        "p95_ms": summaries["faiss_search"]["p95_ms"],
        "within_target": summaries["faiss_search"]["p95_ms"] / 1000.0 <= args.target_p95,
        "recommendation": (
            "No change. Exact search is O(chunks) but vectorised; at this "
            "corpus size it is a small fraction of the budget, and exact "
            "search has no recall loss to trade away. HNSW would only become "
            "worth proposing if this stage approached the budget, and the "
            "brief requires a measured recall comparison before any switch."
        ),
    }
    print()
    print(f"  FAISS: {faiss_note['index_type']}, p95 "
          f"{faiss_note['p95_ms']:.1f} ms -> "
          f"{'no change proposed' if faiss_note['within_target'] else 'propose HNSW, with a measured recall comparison first'}")

    generation: dict = {}
    if args.with_generation:
        from src.pipeline import RAGPipeline

        print()
        print(f"  Timing {args.with_generation} end-to-end answers (LLM calls) ...")
        pipeline = RAGPipeline(retriever=retriever, config=CONFIG)
        generation_times: list[float] = []
        retrieval_times: list[float] = []
        for query in queries[:args.with_generation]:
            start = time.perf_counter()
            answer = pipeline.answer(query)
            elapsed = time.perf_counter() - start
            generation_times.append(elapsed)
            timing = answer.timings or {}
            if timing.get("generation_ms"):
                retrieval_times.append(
                    (timing.get("retrieval_ms", 0.0)) / 1000.0
                )
            print(f"    {elapsed:.2f}s  {query[:62]}")
        generation = {
            "n": len(generation_times),
            "end_to_end": summarise_latencies(generation_times),
            "note": "Dominated by the remote model's queue, not by this code. "
                    "Reported for completeness and excluded from the p95 target.",
        }

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "chunks_in_index": retriever.chunk_count,
        "queries": len(queries),
        "distinct_queries": distinct,
        "config": {
            "vector_top_k": CONFIG.vector_top_k,
            "bm25_top_k": CONFIG.bm25_top_k,
            "rerank_candidates": CONFIG.rerank_candidates,
            "final_top_k": CONFIG.final_top_k,
            "embedding_model": CONFIG.embedding_model,
            "cross_encoder_model": CONFIG.cross_encoder_model,
        },
        "memory_mb": {
            "before_index_load": round(rss_before_load, 1),
            "after_index_load": round(rss_after_load, 1),
            "after_model_warmup": round(rss_after_warmup, 1),
            "peak_during_queries": round(peak_rss, 1),
        },
        "stages": summaries,
        "target_p95_seconds": args.target_p95,
        "measured_p95_seconds": round(p95_seconds, 3),
        "target_met": met,
        "slowest_stage": slowest,
        "faiss": faiss_note,
        "bm25s_comparison": bm25s_result,
        "generation": generation,
    }
    out = Path(args.json)
    if not out.is_absolute():
        out = CONFIG.project_root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print()
    print("=" * 112)
    print(f"  Written: {out}")
    print("=" * 112)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
