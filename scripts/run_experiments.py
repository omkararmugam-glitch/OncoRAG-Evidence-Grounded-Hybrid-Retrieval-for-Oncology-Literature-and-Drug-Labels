"""
Full experiment sweep. Writes JSON + markdown to evaluation/results/.

    python scripts/run_experiments.py
    python scripts/run_experiments.py --k 5 --quick

Three experiments:

  A. RETRIEVAL METHOD    BM25 / vector / hybrid / hybrid+rerank at the default
                         configuration. Which retrieval strategy wins.

  B. CHUNKING            Several chunk_size / chunk_overlap settings. Each one
                         needs its own index, because chunk boundaries change
                         what is embedded - so indexes are rebuilt in memory
                         per configuration rather than read from disk.

  C. TOP-K               Several candidate-count settings over the DEFAULT
                         index. Chunking is fixed here, so one index is built
                         once and reused; only retrieval parameters vary.

Indexes are built in memory and never written to data/indexes/, so a sweep
cannot clobber the index that query.py uses.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.bm25_index import BM25Index
from src.chunking import chunk_documents
from src.config import CONFIG, configure_stdout
from src.embeddings import get_embedding_model
from src.evaluation import (
    METHODS,
    load_eval_set,
    run_comparison,
    save_json,
    score_separation,
    split_answerable,
)
from src.hybrid_retrieval import HybridRetriever
from src.ingestion import load_documents
from src.logging_config import setup_logging
from src.vector_index import VectorIndex

WIDTH = 100

configure_stdout()
LOG_PATH = setup_logging()

RESULTS_DIR = CONFIG.project_root / "evaluation" / "results"

# Experiment B: chunking. Varies the size/overlap trade-off - small chunks are
# precise but lose surrounding context, large chunks carry context but dilute
# the embedding with unrelated text.
# NOTE ON OVERLAP: the largest single section in this knowledge base is 284
# tokens, so at chunk_size=320 no section is ever split and the overlap setting
# has no effect at all - 320/0 and 320/64 produce byte-identical chunks. The
# overlap comparison is therefore run at 220, where 12 sections do split and
# overlap genuinely changes the output.
CHUNK_CONFIGS = [
    {"name": "small-128-20", "chunk_size_tokens": 128, "chunk_overlap_tokens": 20},
    {"name": "default-220-40", "chunk_size_tokens": 220, "chunk_overlap_tokens": 40},
    {"name": "no-overlap-220-0", "chunk_size_tokens": 220, "chunk_overlap_tokens": 0},
    {"name": "large-320-64", "chunk_size_tokens": 320, "chunk_overlap_tokens": 64},
]

# Experiment C: candidate counts. Varies how wide the net is cast before fusion
# and how many survive into the reranker and the prompt.
TOPK_CONFIGS = [
    {"name": "narrow-10-8-3", "vector_top_k": 10, "bm25_top_k": 10,
     "rerank_candidates": 8, "final_top_k": 3},
    {"name": "default-20-18-5", "vector_top_k": 20, "bm25_top_k": 20,
     "rerank_candidates": 18, "final_top_k": 5},
    {"name": "wide-40-30-5", "vector_top_k": 40, "bm25_top_k": 40,
     "rerank_candidates": 30, "final_top_k": 5},
    {"name": "wide-context-40-30-8", "vector_top_k": 40, "bm25_top_k": 40,
     "rerank_candidates": 30, "final_top_k": 8},
]


def rule(char: str = "=") -> str:
    return char * WIDTH


def build_retriever_in_memory(config, documents, model, quiet: bool = True):
    """Ingest -> chunk -> embed -> index, entirely in memory.

    Returns (retriever, n_chunks, build_seconds). Nothing touches
    data/indexes/, so a sweep leaves the interactive demo's index alone.
    """
    started = time.perf_counter()
    chunks = chunk_documents(documents, config)
    vectors = model.encode([c.for_indexing() for c in chunks], show_progress=not quiet)

    vector_index = VectorIndex(config)
    vector_index.build(chunks, vectors)

    bm25_index = BM25Index(config)
    bm25_index.build(chunks)

    retriever = HybridRetriever(vector_index, bm25_index, model, config)
    return retriever, len(chunks), time.perf_counter() - started


def print_table(rows, headers, widths):
    print("  " + " ".join(f"{h:>{w}}" for h, w in zip(headers, widths)))
    print("  " + " ".join("-" * w for w in widths))
    for row in rows:
        print("  " + " ".join(f"{c:>{w}}" for c, w in zip(row, widths)))


def main() -> int:
    parser = argparse.ArgumentParser(description="DomainRAG experiment sweep")
    parser.add_argument("--k", type=int, default=CONFIG.eval_k, help="cutoff K")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="skip the reranker in the sweeps (much faster, method table still full)",
    )
    args = parser.parse_args()
    k = args.k

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc)

    print()
    print(rule())
    print("  DomainRAG - Experiment Sweep")
    print(rule())

    questions = load_eval_set(CONFIG.eval_dataset_path)
    answerable, unanswerable = split_answerable(questions)
    print(f"  Questions      : {len(questions)} "
          f"({len(answerable)} answerable, {len(unanswerable)} unanswerable)")
    print(f"  Cutoff K       : {k}")
    print(f"  Output         : {RESULTS_DIR}")

    documents = load_documents(CONFIG)
    print(f"  Documents      : {len(documents)}")

    model = get_embedding_model(CONFIG)
    model.encode(["warm up"])
    print(rule())

    all_results: dict = {
        "generated_at": started_at.isoformat(),
        "k": k,
        "n_documents": len(documents),
        "n_questions": len(questions),
        "n_answerable": len(answerable),
        "n_unanswerable": len(unanswerable),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "embedding_model": CONFIG.embedding_model,
            "cross_encoder_model": CONFIG.cross_encoder_model,
            "rrf_k": CONFIG.rrf_k,
        },
    }

    # ============================================================ EXPERIMENT A
    print()
    print(rule())
    print("  EXPERIMENT A - Retrieval method comparison (default configuration)")
    print(rule())

    retriever, n_chunks, build_s = build_retriever_in_memory(CONFIG, documents, model)
    retriever._get_reranker().model  # noqa: SLF001 - warm up before timing
    print(f"  Index built: {n_chunks} chunks in {build_s:.1f}s\n")

    method_results = run_comparison(retriever, questions, k, progress=True)

    print()
    print_table(
        [
            [
                r.label,
                f"{r.recall:.3f}",
                f"{r.precision:.3f}",
                f"{r.mrr:.3f}",
                f"{r.hit_rate:.3f}",
                f"{r.ms_per_query:.1f}",
            ]
            for r in (method_results[m] for m, _ in METHODS)
        ],
        ["METHOD", f"Recall@{k}", f"Prec@{k}", "MRR", f"Hit@{k}", "ms/query"],
        [20, 10, 10, 8, 8, 10],
    )

    separation = score_separation(retriever, questions, k)
    all_results["experiment_a_methods"] = {
        "chunks": n_chunks,
        "results": {m: r.to_dict() for m, r in method_results.items()},
        "score_separation": separation,
    }

    # ============================================================ EXPERIMENT B
    print()
    print(rule())
    print("  EXPERIMENT B - Chunking configurations (index rebuilt for each)")
    print(rule())

    sweep_methods = (
        [("hybrid", "Hybrid (RRF)")] if args.quick
        else [("hybrid", "Hybrid (RRF)"), ("hybrid_rerank", "Hybrid + Rerank")]
    )

    chunk_rows = []
    chunk_results = []
    for spec in CHUNK_CONFIGS:
        config = replace(
            CONFIG,
            chunk_size_tokens=spec["chunk_size_tokens"],
            chunk_overlap_tokens=spec["chunk_overlap_tokens"],
        )
        print(f"\n  [{spec['name']}] size={spec['chunk_size_tokens']} "
              f"overlap={spec['chunk_overlap_tokens']}")
        sweep_retriever, chunks_n, build_s = build_retriever_in_memory(
            config, documents, model
        )
        print(f"    -> {chunks_n} chunks, built in {build_s:.1f}s")

        results = run_comparison(
            sweep_retriever, questions, k, methods=sweep_methods, progress=True
        )
        best = results.get("hybrid_rerank") or results["hybrid"]

        chunk_results.append({
            "name": spec["name"],
            "chunk_size_tokens": spec["chunk_size_tokens"],
            "chunk_overlap_tokens": spec["chunk_overlap_tokens"],
            "n_chunks": chunks_n,
            "build_seconds": round(build_s, 2),
            "results": {m: r.to_dict() for m, r in results.items()},
        })
        chunk_rows.append([
            spec["name"], str(chunks_n),
            f"{best.recall:.3f}", f"{best.precision:.3f}",
            f"{best.mrr:.3f}", f"{best.hit_rate:.3f}",
        ])

    print()
    print(f"  Summary ({'hybrid' if args.quick else 'hybrid + rerank'}):")
    print_table(
        chunk_rows,
        ["CONFIG", "CHUNKS", f"Recall@{k}", f"Prec@{k}", "MRR", f"Hit@{k}"],
        [24, 8, 10, 10, 8, 8],
    )
    all_results["experiment_b_chunking"] = chunk_results

    # ============================================================ EXPERIMENT C
    print()
    print(rule())
    print("  EXPERIMENT C - Candidate count / top-K configurations (default chunking)")
    print(rule())

    topk_rows = []
    topk_results = []
    for spec in TOPK_CONFIGS:
        config = replace(
            CONFIG,
            vector_top_k=spec["vector_top_k"],
            bm25_top_k=spec["bm25_top_k"],
            rerank_candidates=spec["rerank_candidates"],
            final_top_k=spec["final_top_k"],
        )
        # Chunking is unchanged, so reuse the Experiment A index and only swap
        # the retrieval parameters. Rebuilding here would waste minutes.
        tuned = HybridRetriever(
            retriever.vector_index, retriever.bm25_index, model, config
        )
        print(f"\n  [{spec['name']}] vector_top_k={spec['vector_top_k']} "
              f"rerank_candidates={spec['rerank_candidates']} "
              f"final_top_k={spec['final_top_k']}")

        # Evaluate at this config's own final_top_k, which is the number of
        # chunks that would actually reach the prompt.
        eval_k = spec["final_top_k"]
        results = run_comparison(
            tuned, questions, eval_k, methods=sweep_methods, progress=True
        )
        best = results.get("hybrid_rerank") or results["hybrid"]

        topk_results.append({
            "name": spec["name"],
            **{key: spec[key] for key in
               ("vector_top_k", "bm25_top_k", "rerank_candidates", "final_top_k")},
            "eval_k": eval_k,
            "results": {m: r.to_dict() for m, r in results.items()},
        })
        topk_rows.append([
            spec["name"], str(eval_k),
            f"{best.recall:.3f}", f"{best.precision:.3f}",
            f"{best.mrr:.3f}", f"{best.hit_rate:.3f}",
            f"{best.ms_per_query:.1f}",
        ])

    print()
    print("  Summary (metrics computed at each configuration's own final_top_k):")
    print_table(
        topk_rows,
        ["CONFIG", "K", "Recall@K", "Prec@K", "MRR", "Hit@K", "ms/query"],
        [24, 4, 10, 10, 8, 8, 10],
    )
    all_results["experiment_c_topk"] = topk_results

    # ================================================================== SAVE
    json_path = save_json(all_results, RESULTS_DIR / "experiments.json")
    markdown_path = write_markdown(all_results, RESULTS_DIR / "RESULTS.md", k, args)

    elapsed = (datetime.now(timezone.utc) - started_at).total_seconds()
    print()
    print(rule())
    print("  SWEEP COMPLETE")
    print(rule())
    print(f"  Total time : {elapsed:.1f}s")
    print(f"  JSON       : {json_path}")
    print(f"  Markdown   : {markdown_path}")
    print(f"  Next       : write/refresh {RESULTS_DIR / 'SUMMARY.md'}")
    print(rule())
    print()
    return 0


def write_markdown(data: dict, path: Path, k: int, args) -> Path:
    """Render every experiment as markdown tables."""
    lines: list[str] = []
    add = lines.append

    add("# DomainRAG - Experiment Results")
    add("")
    add(f"Generated: {data['generated_at']}")
    add("")
    add(f"- Documents: {data['n_documents']}")
    add(f"- Questions: {data['n_questions']} "
        f"({data['n_answerable']} answerable, {data['n_unanswerable']} unanswerable)")
    add(f"- Embedding model: `{data['environment']['embedding_model']}`")
    add(f"- Cross-encoder: `{data['environment']['cross_encoder_model']}`")
    add(f"- RRF k: {data['environment']['rrf_k']}")
    add("")
    add("All retrieval metrics are computed over the **answerable** questions only.")
    add("Unanswerable questions have no relevant documents, so recall, precision and")
    add("MRR are undefined for them; they are analysed separately.")
    add("")

    # --- A
    a = data["experiment_a_methods"]
    add("## Experiment A - Retrieval method")
    add("")
    add(f"Default configuration, {a['chunks']} chunks, K={k}.")
    add("")
    add(f"| Method | Recall@{k} | Precision@{k} | MRR | Hit Rate@{k} | ms/query |")
    add("| --- | ---: | ---: | ---: | ---: | ---: |")
    for method, _label in METHODS:
        r = a["results"][method]
        add(f"| {r['label']} | {r['recall']:.3f} | {r['precision']:.3f} | "
            f"{r['mrr']:.3f} | {r['hit_rate']:.3f} | {r['ms_per_query']:.1f} |")
    add("")

    sep = a["score_separation"]
    add("### Unanswerable questions - score separation")
    add("")
    add(f"| Group | n | Mean top-1 rerank score | Boundary |")
    add("| --- | ---: | ---: | ---: |")
    add(f"| Answerable | {sep['answerable']['n']} | "
        f"{sep['answerable']['mean_top_score']:+.3f} | "
        f"min {sep['answerable']['min_top_score']:+.3f} |")
    add(f"| Unanswerable | {sep['unanswerable']['n']} | "
        f"{sep['unanswerable']['mean_top_score']:+.3f} | "
        f"max {sep['unanswerable']['max_top_score']:+.3f} |")
    add("")
    add(f"Cleanly separable by a score threshold: "
        f"**{'yes' if sep['cleanly_separable'] else 'no - the ranges overlap'}**")
    add("")

    # --- B
    add("## Experiment B - Chunk size and overlap")
    add("")
    add("Each configuration rebuilds the index, because chunk boundaries change what")
    add("gets embedded.")
    add("")
    label = "Hybrid + Rerank" if not args.quick else "Hybrid (RRF)"
    add(f"| Config | Size | Overlap | Chunks | Recall@{k} | Precision@{k} | MRR | Hit@{k} |")
    add("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in data["experiment_b_chunking"]:
        r = row["results"].get("hybrid_rerank") or row["results"]["hybrid"]
        add(f"| `{row['name']}` | {row['chunk_size_tokens']} | "
            f"{row['chunk_overlap_tokens']} | {row['n_chunks']} | "
            f"{r['recall']:.3f} | {r['precision']:.3f} | {r['mrr']:.3f} | "
            f"{r['hit_rate']:.3f} |")
    add("")
    add(f"(Metrics shown for **{label}**.)")
    add("")

    # --- C
    add("## Experiment C - Candidate counts and top-K")
    add("")
    add("Default chunking throughout; only retrieval parameters vary. Metrics are")
    add("computed at each configuration's own `final_top_k`, since that is how many")
    add("chunks actually reach the prompt.")
    add("")
    add("| Config | vector_top_k | rerank_candidates | final_top_k | Recall@K | "
        "Precision@K | MRR | Hit@K | ms/query |")
    add("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in data["experiment_c_topk"]:
        r = row["results"].get("hybrid_rerank") or row["results"]["hybrid"]
        add(f"| `{row['name']}` | {row['vector_top_k']} | {row['rerank_candidates']} | "
            f"{row['final_top_k']} | {r['recall']:.3f} | {r['precision']:.3f} | "
            f"{r['mrr']:.3f} | {r['hit_rate']:.3f} | {r['ms_per_query']:.1f} |")
    add("")
    add("Note: Precision@K falls mechanically as K grows, because the denominator")
    add("grows while the number of relevant chunks does not. Compare Recall and MRR")
    add("across K, not Precision.")
    add("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
