"""
Fusion-method and reranker-pool sweep (task 8.2).

    python scripts/run_fusion_experiments.py
    python scripts/run_fusion_experiments.py --k 5 --no-rerank

Three sweeps, all retrieval-only (no LLM calls, no API quota used):

  A. RRF k          10, 30, 60 (default), 100
  B. Convex alpha   0.0, 0.3, 0.5, 0.7, 1.0
                    (0.0 and 1.0 are included as sanity anchors: they must
                     reproduce BM25-only and vector-only exactly.)
  C. Reranker pool  10, 20, 40 candidates fed INTO the cross-encoder.
                    This asks a different question from final_top_k: do the
                    relevant chunks even REACH the reranker? Measured as
                    pool recall - the fraction of relevant documents present in
                    the fused candidate pool before reranking - which is the
                    ceiling on what reranking can possibly achieve.

Writes evaluation/results/fusion_and_pool_experiments.json and
evaluation/results/FUSION_AND_POOL.md.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.evaluation import (
    evaluate_method,
    evaluate_question,
    load_eval_set,
    mean,
    save_json,
    split_answerable,
)
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import setup_logging
from src.vector_index import IndexNotBuiltError

WIDTH = 96
configure_stdout()
LOG_PATH = setup_logging()

RESULTS_DIR = CONFIG.project_root / "evaluation" / "results"

RRF_K_VALUES = [10, 30, 60, 100]
ALPHA_VALUES = [0.0, 0.3, 0.5, 0.7, 1.0]
POOL_SIZES = [10, 20, 40]


def rule(char: str = "=") -> str:
    return char * WIDTH


def row(cells, widths):
    return "  " + " ".join(f"{c:>{w}}" for c, w in zip(cells, widths))


def main() -> int:
    parser = argparse.ArgumentParser(description="Fusion and pool-size sweep")
    parser.add_argument("--k", type=int, default=CONFIG.eval_k)
    parser.add_argument(
        "--no-rerank", action="store_true",
        help="measure fusion quality directly, without the reranker on top",
    )
    args = parser.parse_args()
    k = args.k
    method = "hybrid" if args.no_rerank else "hybrid_rerank"
    started_at = datetime.now(timezone.utc)

    print()
    print(rule())
    print("  DomainRAG - Fusion method / parameter / pool-size sweep")
    print(rule())

    questions = load_eval_set(CONFIG.eval_dataset_path)
    answerable, _ = split_answerable(questions)

    try:
        base = HybridRetriever.load(CONFIG)
    except (IndexNotBuiltError, RuntimeError) as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    print(f"  Questions       : {len(answerable)} answerable")
    print(f"  Cutoff K        : {k}")
    print(f"  Scored with     : {method}")
    print(f"  Chunks indexed  : {base.chunk_count}")
    print(rule())

    base.embedding_model.encode(["warm up"])
    base._get_reranker().model  # noqa: SLF001
    print("  Models warm.\n")

    results: dict = {
        "generated_at": started_at.isoformat(),
        "k": k,
        "scored_with": method,
        "n_answerable": len(answerable),
        "chunks": base.chunk_count,
    }

    def retriever_with(**overrides) -> HybridRetriever:
        """New retriever over the SAME indexes, different retrieval settings."""
        return HybridRetriever(
            base.vector_index, base.bm25_index, base.embedding_model,
            replace(CONFIG, **overrides),
        )

    # ------------------------------------------------------------ A: RRF k
    print(rule())
    print("  A. RRF k parameter")
    print(rule())
    headers = ["rrf_k", f"Recall@{k}", f"Prec@{k}", "MRR", f"Hit@{k}", "ms/query"]
    widths = [8, 10, 10, 8, 8, 10]
    print(row(headers, widths))
    print(row(["-" * w for w in widths], widths))

    rrf_rows = []
    for value in RRF_K_VALUES:
        r = evaluate_method(
            retriever_with(fusion_method="rrf", rrf_k=value), answerable, method, k
        )
        rrf_rows.append({"rrf_k": value, **r.to_dict()})
        marker = "  <- default" if value == 60 else ""
        print(row([str(value), f"{r.recall:.3f}", f"{r.precision:.3f}",
                   f"{r.mrr:.3f}", f"{r.hit_rate:.3f}", f"{r.ms_per_query:.1f}"],
                  widths) + marker)
    results["rrf_k_sweep"] = rrf_rows

    # ------------------------------------------------------ B: convex alpha
    print()
    print(rule())
    print("  B. Convex combination - alpha (weight on the DENSE retriever)")
    print(rule())
    headers = ["alpha", f"Recall@{k}", f"Prec@{k}", "MRR", f"Hit@{k}", "ms/query"]
    print(row(headers, widths))
    print(row(["-" * w for w in widths], widths))

    alpha_rows = []
    for value in ALPHA_VALUES:
        r = evaluate_method(
            retriever_with(fusion_method="convex", convex_alpha=value),
            answerable, method, k,
        )
        alpha_rows.append({"alpha": value, **r.to_dict()})
        note = {0.0: "  (= BM25 only)", 1.0: "  (= vector only)",
                0.5: "  <- default"}.get(value, "")
        print(row([f"{value:.1f}", f"{r.recall:.3f}", f"{r.precision:.3f}",
                   f"{r.mrr:.3f}", f"{r.hit_rate:.3f}", f"{r.ms_per_query:.1f}"],
                  widths) + note)
    results["convex_alpha_sweep"] = alpha_rows

    # --------------------------------------------------- C: reranker pool
    print()
    print(rule())
    print("  C. Reranker candidate pool size (chunks fed INTO the cross-encoder)")
    print(rule())
    print("  'pool recall' = fraction of relevant documents present in the fused")
    print("  pool BEFORE reranking. It is the ceiling on what reranking can reach:")
    print("  a document missing from the pool cannot be recovered by re-scoring.")
    print()
    headers = ["pool", "pool recall", f"Recall@{k}", f"Prec@{k}", "MRR", "ms/query"]
    widths = [8, 12, 10, 10, 8, 10]
    print(row(headers, widths))
    print(row(["-" * w for w in widths], widths))

    pool_rows = []
    for size in POOL_SIZES:
        config = replace(CONFIG, rerank_candidates=size)
        tuned = retriever_with(rerank_candidates=size)

        # Pool recall: look at the fused candidates before the reranker sees them.
        pool_recalls = []
        started = time.perf_counter()
        for q in answerable:
            relevant = set(q["relevant_documents"])
            fused = tuned.retrieve_hybrid(q["question"], top_k=size, use_reranker=False)
            found = {c.chunk.document_id for c in fused[:size]} & relevant
            pool_recalls.append(len(found) / len(relevant) if relevant else 0.0)
        pool_seconds = time.perf_counter() - started

        r = evaluate_method(tuned, answerable, method, k)
        pool_rows.append({
            "rerank_candidates": size,
            "pool_recall": mean(pool_recalls),
            "pool_ms_per_query": pool_seconds / len(answerable) * 1000.0,
            **r.to_dict(),
        })
        marker = "  <- default" if size == 20 else ""
        print(row([str(size), f"{mean(pool_recalls):.3f}", f"{r.recall:.3f}",
                   f"{r.precision:.3f}", f"{r.mrr:.3f}", f"{r.ms_per_query:.1f}"],
                  widths) + marker)
    results["pool_size_sweep"] = pool_rows

    # ------------------------------------------------------------------ save
    # The reranked run is the headline artefact; the no-rerank run is saved
    # alongside it, because the two tell opposite stories and both matter.
    suffix = "_norerank" if args.no_rerank else ""
    json_path = save_json(
        results, RESULTS_DIR / f"fusion_and_pool_experiments{suffix}.json"
    )
    md_path = write_markdown(
        results, RESULTS_DIR / f"FUSION_AND_POOL{suffix.upper()}.md", k, method
    )

    print()
    print(rule())
    print(f"  Done in {(datetime.now(timezone.utc) - started_at).total_seconds():.1f}s")
    print(f"  JSON     : {json_path}")
    print(f"  Markdown : {md_path}")
    print(rule())
    print()
    return 0


def write_markdown(data: dict, path: Path, k: int, method: str) -> Path:
    lines: list[str] = []
    add = lines.append

    def best(rows, key, metric="recall"):
        return max(rows, key=lambda r: (r[metric], r["mrr"], r["precision"]))

    add("# Fusion method, parameters, and reranker pool size")
    add("")
    add(f"Generated: {data['generated_at']}")
    add(f"Scored with **{method}**, K={k}, over {data['n_answerable']} answerable "
        f"questions and {data['chunks']} chunks.")
    add("")
    add("All three sweeps are retrieval-only - no LLM calls, no API quota used.")
    add("")

    # A
    add("## A. RRF `k`")
    add("")
    add(f"| rrf_k | Recall@{k} | Precision@{k} | MRR | Hit@{k} | ms/query |")
    add("| --- | ---: | ---: | ---: | ---: | ---: |")
    for r in data["rrf_k_sweep"]:
        star = " *(default)*" if r["rrf_k"] == 60 else ""
        add(f"| {r['rrf_k']}{star} | {r['recall']:.3f} | {r['precision']:.3f} | "
            f"{r['mrr']:.3f} | {r['hit_rate']:.3f} | {r['ms_per_query']:.1f} |")
    winner = best(data["rrf_k_sweep"], "rrf_k")
    add("")
    add(f"**Best: k={winner['rrf_k']}** (Recall {winner['recall']:.3f}, "
        f"MRR {winner['mrr']:.3f}).")
    add("")

    # B
    add("## B. Convex combination `alpha`")
    add("")
    add("`alpha` is the weight on the DENSE retriever: 1.0 = dense only, "
        "0.0 = BM25 only.")
    add("")
    add(f"| alpha | Recall@{k} | Precision@{k} | MRR | Hit@{k} | ms/query |")
    add("| --- | ---: | ---: | ---: | ---: | ---: |")
    for r in data["convex_alpha_sweep"]:
        note = {0.0: " *(= BM25 only)*", 1.0: " *(= vector only)*",
                0.5: " *(default)*"}.get(r["alpha"], "")
        add(f"| {r['alpha']:.1f}{note} | {r['recall']:.3f} | {r['precision']:.3f} | "
            f"{r['mrr']:.3f} | {r['hit_rate']:.3f} | {r['ms_per_query']:.1f} |")
    winner = best(data["convex_alpha_sweep"], "alpha")
    add("")
    add(f"**Best: alpha={winner['alpha']:.1f}** (Recall {winner['recall']:.3f}, "
        f"MRR {winner['mrr']:.3f}).")
    add("")

    # C
    add("## C. Reranker candidate pool")
    add("")
    add("**Pool recall** is the fraction of relevant documents present in the fused")
    add("candidate pool *before* reranking. It is the ceiling on what reranking can")
    add("achieve: a document missing from the pool cannot be recovered by re-scoring.")
    add("")
    add(f"| Pool size | Pool recall | Recall@{k} | Precision@{k} | MRR | ms/query |")
    add("| --- | ---: | ---: | ---: | ---: | ---: |")
    for r in data["pool_size_sweep"]:
        star = " *(default)*" if r["rerank_candidates"] == 20 else ""
        add(f"| {r['rerank_candidates']}{star} | {r['pool_recall']:.3f} | "
            f"{r['recall']:.3f} | {r['precision']:.3f} | {r['mrr']:.3f} | "
            f"{r['ms_per_query']:.1f} |")
    add("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
