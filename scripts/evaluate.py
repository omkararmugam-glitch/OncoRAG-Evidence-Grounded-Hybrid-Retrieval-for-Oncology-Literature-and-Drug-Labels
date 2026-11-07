"""
Retrieval evaluation: BM25-only vs vector-only vs hybrid vs hybrid+reranked.

    python scripts/evaluate.py
    python scripts/evaluate.py --k 3
    python scripts/evaluate.py --per-question     # per-question hit/miss + misses
    python scripts/evaluate.py --abstention       # ask the LLM the unanswerable questions
    python scripts/evaluate.py --save evaluation/results/run.json

Metrics are at the DOCUMENT level and are computed over the ANSWERABLE questions
only; unanswerable ones have no relevant documents, so recall/precision/MRR are
undefined for them and they are reported separately. See src/evaluation.py.

  Recall@K     Of the documents that should have been found, what fraction
               appeared in the top K? The headline number: a document the
               retriever misses is one the LLM can never cite.
  Precision@K  Of the K retrieved chunks, what fraction came from a relevant
               document? How much of the context budget is signal, not noise.
  MRR          1/rank of the FIRST relevant result, averaged. Sensitive to
               ordering, which is where reranking shows up.
  Hit Rate@K   Fraction of questions with at least one relevant chunk in top K.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.evaluation import (
    METHODS,
    comparison_markdown_table,
    load_eval_set,
    mean,
    run_comparison,
    save_json,
    score_separation,
    split_answerable,
)
from src.evaluation import evaluate_required_sections
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import setup_logging
from src.vector_index import IndexNotBuiltError

WIDTH = 92

configure_stdout()
# Console (stderr, LOG_LEVEL, default INFO) + rotating file in logs/.
LOG_PATH = setup_logging()


def rule(char: str = "=") -> str:
    return char * WIDTH


def main() -> int:
    parser = argparse.ArgumentParser(description="DomainRAG retrieval evaluation")
    parser.add_argument("--k", type=int, default=CONFIG.eval_k, help="cutoff K")
    parser.add_argument(
        "--per-question", action="store_true", help="print per-question hit/miss"
    )
    parser.add_argument(
        "--abstention",
        action="store_true",
        help="run the unanswerable questions through the LLM and check it declines "
        "(needs an API key; costs one API call per unanswerable question)",
    )
    parser.add_argument(
        "--save", type=str, default=None, help="write results as JSON to this path"
    )
    parser.add_argument(
        "--abstention-interval",
        type=float,
        default=8.0,
        help="seconds to wait between abstention-check API calls, to stay inside "
        "the free-tier per-minute quota (default 8)",
    )
    args = parser.parse_args()
    k = args.k

    print()
    print(rule())
    print("  DomainRAG - Retrieval Evaluation")
    print(rule())

    try:
        questions = load_eval_set(CONFIG.eval_dataset_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    answerable, unanswerable = split_answerable(questions)

    print(f"  Evaluation questions : {len(questions)} "
          f"({len(answerable)} answerable, {len(unanswerable)} unanswerable)")
    print(f"  Cutoff K             : {k}")

    try:
        retriever = HybridRetriever.load(CONFIG)
    except (IndexNotBuiltError, RuntimeError) as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    print(f"  Chunks indexed       : {retriever.chunk_count}")
    print(f"  RRF k                : {CONFIG.rrf_k}")
    print(f"  Rerank candidates    : {CONFIG.rerank_candidates}")
    print(rule())
    print()

    # Warm both models before timing, so the first method measured does not
    # absorb model-loading cost and look artificially slow.
    print("  Warming up models...")
    retriever.embedding_model.encode(["warm up"])
    retriever._get_reranker().model  # noqa: SLF001
    print("  Ready.\n")

    results = run_comparison(retriever, questions, k, progress=True)

    # ------------------------------------------------------------ main table
    print()
    print(rule())
    print(f"  RETRIEVAL COMPARISON  (n={len(answerable)} answerable questions, K={k})")
    print(rule())
    print(
        f"  {'METHOD':<20} {'Recall@K':>10} {'Precision@K':>13} "
        f"{'MRR':>8} {'HitRate@K':>11} {'ms/query':>10}"
    )
    print(f"  {'-' * 20} {'-' * 10} {'-' * 13} {'-' * 8} {'-' * 11} {'-' * 10}")

    best_recall = max(r.recall for r in results.values())
    for method, _label in METHODS:
        r = results[method]
        marker = "  <-- best recall" if r.recall == best_recall else ""
        print(
            f"  {r.label:<20} {r.recall:>10.3f} {r.precision:>13.3f} "
            f"{r.mrr:>8.3f} {r.hit_rate:>11.3f} {r.ms_per_query:>10.1f}{marker}"
        )
    print(rule())

    # -------------------------------------------------------- deltas vs BM25
    baseline = results["bm25"]
    print()
    print("  Improvement over the BM25-only baseline:")
    print(f"  {'METHOD':<20} {'dRecall':>10} {'dPrecision':>12} {'dMRR':>10}")
    print(f"  {'-' * 20} {'-' * 10} {'-' * 12} {'-' * 10}")
    for method, _label in METHODS[1:]:
        r = results[method]
        print(
            f"  {r.label:<20} {r.recall - baseline.recall:>+10.3f} "
            f"{r.precision - baseline.precision:>+12.3f} "
            f"{r.mrr - baseline.mrr:>+10.3f}"
        )

    # ------------------------------------------------------- breakdown slices
    for field_name, title in [
        ("tier", "knowledge-base tier"),
        ("span", "answer span (single vs multi document)"),
        ("type", "question style"),
    ]:
        values = sorted({q.get(field_name, "unknown") for q in answerable})
        print()
        print(f"  Recall@{k} by {title}:")
        print(f"  {'METHOD':<20} " + " ".join(f"{v:>18}" for v in values))
        print(f"  {'-' * 20} " + " ".join("-" * 18 for _ in values))
        for method, _label in METHODS:
            cells = []
            for value in values:
                subset = [
                    results[method].per_question[q["id"]]["metrics"]["recall"]
                    for q in answerable
                    if q.get(field_name, "unknown") == value
                ]
                cells.append(f"{mean(subset):>18.3f}")
            print(f"  {results[method].label:<20} " + " ".join(cells))

    # ------------------------------------------- section-level assertions
    # Document-level recall passes as soon as ANY chunk of the right document
    # reaches the prompt. Some questions need a stricter claim - that the right
    # SECTION of it did - which is what several diagnosed bugs were about.
    section_checks = []
    for question in answerable:
        if not question.get("required_sections"):
            continue
        retrieved = retriever.retrieve(
            question["question"], method="hybrid_rerank", top_k=k
        )
        result = evaluate_required_sections(retrieved, question)
        section_checks.append({"id": question["id"], **result})

    if section_checks:
        print()
        print(rule())
        print("  SECTION-LEVEL ASSERTIONS (stricter than document recall)")
        print(rule())
        for entry in section_checks:
            mark = "PASS" if entry["passed"] else "FAIL"
            print(f"  [{mark}] {entry['id']}")
            for c in entry["checks"]:
                print(f"      {c['document']}")
                print(f"        required : {c['required_section_prefixes']}")
                print(f"        retrieved: {c['sections_actually_retrieved'] or 'document not retrieved'}")
        failed_sections = [e['id'] for e in section_checks if not e['passed']]
        if failed_sections:
            print()
            print(f"  {len(failed_sections)} question(s) retrieve the right DOCUMENT "
                  "but the wrong SECTION of it: " + ", ".join(failed_sections))

    # ------------------------------------------------ unanswerable questions
    separation = score_separation(retriever, questions, k)
    print()
    print(rule())
    print(f"  UNANSWERABLE QUESTIONS  (n={len(unanswerable)})")
    print(rule())
    print("  Retrieval always returns its nearest chunks - it cannot return")
    print("  nothing - so what should differ on an out-of-scope question is the")
    print("  reranker's confidence, not the count.")
    print()
    print(f"  Answerable   : mean top-1 rerank score "
          f"{separation['answerable']['mean_top_score']:+.3f}  "
          f"(min {separation['answerable']['min_top_score']:+.3f})")
    print(f"  Unanswerable : mean top-1 rerank score "
          f"{separation['unanswerable']['mean_top_score']:+.3f}  "
          f"(max {separation['unanswerable']['max_top_score']:+.3f})")
    print(f"  Cleanly separable by a score threshold: "
          f"{'YES' if separation['cleanly_separable'] else 'NO (ranges overlap)'}")
    if not separation["cleanly_separable"]:
        print("  -> A score cutoff alone would not be safe. The grounding rules in")
        print("     the system prompt are what produce the refusal; run with")
        print("     --abstention to verify that end to end.")

    abstention = None
    if args.abstention:
        print()
        print(rule())
        print("  ABSTENTION CHECK (live LLM calls)")
        print(rule())
        from src.evaluation import check_abstention
        from src.pipeline import RAGPipeline

        pipeline = RAGPipeline(retriever=retriever, config=CONFIG)
        if not pipeline.provider.is_available() or pipeline.provider.name == "none":
            print("  SKIPPED: no LLM API key configured. Set GEMINI_API_KEY in .env.")
        else:
            abstention = check_abstention(
                pipeline, questions, min_interval_seconds=args.abstention_interval
            )
            a = abstention
            # Two different quantities, always labelled - never just "refusals".
            print(f"  Gate-only refusals      : {a['gate_refused']}/{a['n']} "
                  f"({a['gate_only_rate']:.0%})  refused in code, no model call")
            print(f"  Total end-to-end refusals: {a['end_to_end_refused']}/{a['n_scored']} "
                  f"({a['end_to_end_rate']:.0%})  gate + model declined")
            print(f"    of which the model declined: {a['llm_refused']}; "
                  f"model answered anyway: {a['answered']}")
            if a["n_errors"]:
                print(
                    f"  {a['n_errors']} question(s) could not be scored because "
                    "generation failed (rate limit or network) - excluded from the "
                    "end-to-end rate, not counted as failures."
                )
            print()
            marks = {"gate": "GATE", "llm": "LLM ", "answered": "FAIL", "error": "ERR "}
            for row in a["questions"]:
                print(f"  [{marks[row['outcome']]}] {row['id']}: {row['question'][:64]}")
                if row["outcome"] == "answered":
                    print(f"          answered: {row['answer_preview'][:110]}...")
                elif row["outcome"] == "error":
                    print(f"          error: {(row['error'] or '')[:100]}")

    # ------------------------------------------------------- per-question view
    if args.per_question:
        print()
        print(rule())
        print("  PER-QUESTION HIT/MISS  (1 = at least one relevant doc in top K)")
        print(rule())
        print(f"  {'ID':<5} {'BM25':>6} {'VEC':>6} {'HYB':>6} {'HYB+RR':>8}  QUESTION")
        print(f"  {'-' * 5} {'-' * 6} {'-' * 6} {'-' * 6} {'-' * 8}  {'-' * 40}")
        for question in answerable:
            cells = [
                f"{int(results[m].per_question[question['id']]['metrics']['hit']):>6}"
                for m, _ in METHODS[:3]
            ]
            cells.append(
                f"{int(results['hybrid_rerank'].per_question[question['id']]['metrics']['hit']):>8}"
            )
            text = question["question"]
            if len(text) > 46:
                text = text[:43] + "..."
            print(f"  {question['id']:<5} " + " ".join(cells) + f"  {text}")

        misses = [
            q for q in answerable
            if results["hybrid_rerank"].per_question[q["id"]]["metrics"]["hit"] == 0.0
        ]
        if misses:
            print()
            print("  Questions still missed by Hybrid + Rerank:")
            for question in misses:
                got = results["hybrid_rerank"].per_question[question["id"]]["top_docs"]
                print(f"    {question['id']}: {question['question']}")
                print(f"      expected: {question['relevant_documents']}")
                print(f"      returned: {got}")
        else:
            print("\n  Hybrid + Rerank found a relevant document for every question.")

    # ------------------------------------------------------------------ save
    if args.save:
        payload = {
            "k": k,
            "n_answerable": len(answerable),
            "n_unanswerable": len(unanswerable),
            "chunks_indexed": retriever.chunk_count,
            "config": {
                "chunk_size_tokens": CONFIG.chunk_size_tokens,
                "chunk_overlap_tokens": CONFIG.chunk_overlap_tokens,
                "vector_top_k": CONFIG.vector_top_k,
                "bm25_top_k": CONFIG.bm25_top_k,
                "rrf_k": CONFIG.rrf_k,
                "rerank_candidates": CONFIG.rerank_candidates,
                "final_top_k": CONFIG.final_top_k,
            },
            "methods": {m: r.to_dict() for m, r in results.items()},
            "score_separation": separation,
            "abstention": abstention,
            "markdown_table": comparison_markdown_table(results, k),
        }
        path = save_json(payload, Path(args.save))
        print(f"\n  Results written to {path}")

    print()
    print(rule())
    print("  Notes on reading this table:")
    print("   - BM25 wins on rare literal tokens (drug names, 'eGFR', '875 mg').")
    print("   - Vector search wins on paraphrased questions with no shared words.")
    print("   - RRF fuses them on RANK, so neither score scale dominates the other.")
    print("   - Reranking rarely changes recall (the candidate set is the same);")
    print("     it improves MRR and precision by reordering what was already found.")
    if LOG_PATH:
        print(f"   - Full run log: {LOG_PATH}")
    print(rule())
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
