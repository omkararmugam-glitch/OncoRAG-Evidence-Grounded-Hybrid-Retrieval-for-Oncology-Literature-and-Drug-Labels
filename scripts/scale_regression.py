"""
Part 4 of the scale-up: re-run every question that worked at 24 documents
against the 4,000+ document corpus, retrieval-only, and report what moved.

    python scripts/scale_regression.py
    python scripts/scale_regression.py --json evaluation/results/scale_regression.json

WHAT THIS MEASURES, AND WHY RETRIEVAL-ONLY
------------------------------------------
Growing the corpus 170x cannot make retrieval better. The question is how much
worse, and WHERE: a chunk can be lost because the candidate pool no longer
contains it (a recall failure in dense or BM25), because the cross-encoder now
ranks something else above it (a reranking failure), or because the relevance
gate rejects the pool (a gating failure). Those have different fixes, so the
report attributes each loss to one of them.

No answers are generated. An LLM call adds cost, non-determinism and a second
explanation for every change, and none of it is needed to answer "is the
right document still being retrieved". Generation is measured separately, in
Part 7, on a small subset.

THE BASELINE IS A FILE, NOT A MEMORY
------------------------------------
Before-and-after numbers come from
evaluation/baseline_small/coverage_sweep_v1_small.json, captured at Part 0
from the 24-document corpus. The pre-scale documents themselves are unchanged
and byte-identical (tests/test_new_tiers.py proves the chunking is), so the
comparison is between two retrievals over the same target text - the only
variable is the 4,000 documents competing with it.

WHAT COUNTS AS A REGRESSION
---------------------------
A question regresses when the expected document is no longer in the reranked
pool that the pipeline would use (the top `rerank_candidates` after fusion), or
when it is in the pool but the pool's top score falls below the gate's pool
floor so no answer would be produced. A drop in rank that keeps the document
inside the pool and inside final_top_k is reported as a MOVE, not a
regression: it changes nothing about what reaches the prompt.

Questions are also reported when they IMPROVE, because a corpus that adds
better sources for a question genuinely can.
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
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import get_logger, setup_logging
from src.measure import summarise_latencies

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

BASELINE_DIR = CONFIG.project_root / "evaluation" / "baseline_small"
BASELINE_SWEEP = BASELINE_DIR / "coverage_sweep_v1_small.json"
BASELINE_GATE = BASELINE_DIR / "gate_scores_v1_small.json"
ONCOLOGY_EVAL_SET = CONFIG.project_root / "evaluation" / "oncology_eval_set.json"

BASELINE_MANIFEST = BASELINE_DIR / "ingestion_manifest_v1_small.json"


def load_pre_scale_documents() -> set[str]:
    """The exact 24 document ids the pre-scale corpus held.

    Read from the baseline ingestion manifest rather than inferred from a tier
    prefix: the scale-up added thousands of documents to those same three
    tiers, so "its id starts with clinical_reference/" says nothing about
    whether a document existed before. This set is what makes "which NEW
    documents now outrank it" a true statement.
    """
    if not BASELINE_MANIFEST.exists():
        return set()
    payload = json.loads(BASELINE_MANIFEST.read_text(encoding="utf-8"))
    return set(payload.get("documents", {}))


def load_baseline_sweep() -> dict[tuple[str, str], dict]:
    """{(question, document): baseline row} from the pre-scale sweep."""
    if not BASELINE_SWEEP.exists():
        return {}
    payload = json.loads(BASELINE_SWEEP.read_text(encoding="utf-8"))
    return {
        (row["question"], row["document"]): row
        for row in payload.get("rows", [])
    }


BASELINE_ONCOLOGY = BASELINE_DIR / "oncology_eval_results_v1_small.json"


def load_multi_factor() -> list[dict]:
    """The pre-scale multi-factor questions, with their BASELINE ground truth.

    The question definitions in evaluation/oncology_eval_set.json carry no
    required_documents - they are assertion-based, checked against a generated
    answer. For a retrieval-only regression that is nothing to compare against,
    so the ground truth comes from the baseline RUN instead: the documents that
    actually reached the prompt pre-scale, and the per-factor top scores the
    factor passes produced. Those are recorded in
    evaluation/baseline_small/oncology_eval_results_v1_small.json.

    That makes the test "is the material this question was answered from still
    retrievable", which is the question Part 4 is actually asking.
    """
    if not ONCOLOGY_EVAL_SET.exists():
        return []
    payload = json.loads(ONCOLOGY_EVAL_SET.read_text(encoding="utf-8"))
    questions = payload.get("multi_factor", [])

    baseline: dict[str, dict] = {}
    if BASELINE_ONCOLOGY.exists():
        previous = json.loads(BASELINE_ONCOLOGY.read_text(encoding="utf-8"))
        for row in previous.get("multi_factor", []):
            baseline[row["question"]] = row

    out = []
    for entry in questions:
        previous = baseline.get(entry["question"])
        if previous:
            entry = dict(entry)
            entry["baseline_documents"] = sorted({
                block["document"] for block in previous.get("context", [])
            })
            entry["baseline_factor_passes"] = previous.get("factor_passes", [])
        out.append(entry)
    return out


# The subject of each pre-scale out-of-corpus question, as terms that can be
# searched for in the indexed text. These exist so that "the gate now admits
# this question" can be separated into two very different findings:
#
#   the corpus NOW COVERS the subject -> admitting it is correct, and the
#   question has simply stopped being a test of refusal;
#   the corpus still does NOT cover it -> the gate genuinely got worse.
#
# Without this split, a corpus that grew to cover the old test set would look
# exactly like a gate that broke.
OUT_OF_CORPUS_PROBES: dict[str, tuple[str, ...]] = {
    "What is the treatment for stage II cholangiocarcinoma?":
        ("cholangiocarcinoma", "bile duct cancer"),
    "How is chronic lymphocytic leukemia treated?":
        ("chronic lymphocytic leukemia", "chronic lymphocytic leukaemia"),
    "What chemotherapy is used for small cell lung cancer?":
        ("small cell lung cancer", "small-cell lung carcinoma"),
    "What is the treatment for stage II rectal cancer?":
        ("rectal cancer", "rectal carcinoma"),
    "What does the documentation say about stage III Merkel cell carcinoma?":
        ("merkel cell",),
    "What are the treatment options for pleural mesothelioma?":
        ("mesothelioma",),
    "How is Ewing sarcoma treated in adults?":
        ("ewing sarcoma",),
    "How is IDH-mutant glioblastoma treated?":
        ("glioblastoma", "idh-mutant", "idh mutation"),
}


def load_out_of_corpus() -> list[dict]:
    if not ONCOLOGY_EVAL_SET.exists():
        return []
    payload = json.loads(ONCOLOGY_EVAL_SET.read_text(encoding="utf-8"))
    rows = payload.get("out_of_corpus", [])
    for entry in rows:
        entry["probe_terms"] = OUT_OF_CORPUS_PROBES.get(entry["question"], ())
    return rows


def count_chunks_mentioning(terms: tuple[str, ...]) -> tuple[int, list[str]]:
    """How many indexed chunks contain any of `terms`, plus example documents.

    Substring search over the indexed text, not a retrieval: retrieval always
    returns something, so "the retriever found nothing" is not evidence of
    absence. "No chunk contains this phrase" is.
    """
    if not terms:
        return (-1, [])
    metadata = Path(CONFIG.metadata_path)
    if not metadata.exists():
        return (-1, [])
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    needles = [t.lower() for t in terms]
    hits = 0
    documents: list[str] = []
    for chunk in payload["chunks"]:
        blob = (chunk.get("title", "") + " " + chunk.get("text", "")).lower()
        if any(needle in blob for needle in needles):
            hits += 1
            if chunk["document_id"] not in documents and len(documents) < 4:
                documents.append(chunk["document_id"])
    return (hits, documents)


def rank_of_document(items: list, document_id: str) -> tuple[int | None, float | None]:
    """1-based rank and score of the first chunk from `document_id`."""
    for position, item in enumerate(items, start=1):
        if item.chunk.document_id == document_id:
            return position, item.score
    return None, None


def probe(retriever: HybridRetriever, question: str, document_id: str) -> dict:
    """Run every stage for one question and locate the expected document."""
    timings: dict[str, float] = {}

    start = time.perf_counter()
    dense = retriever.retrieve_vector(question, CONFIG.vector_top_k)
    timings["dense_s"] = time.perf_counter() - start

    start = time.perf_counter()
    sparse = retriever.retrieve_bm25(question, CONFIG.bm25_top_k)
    timings["bm25_s"] = time.perf_counter() - start

    start = time.perf_counter()
    fused = retriever.retrieve_hybrid(question, CONFIG.rerank_candidates, use_reranker=False)
    timings["fused_s"] = time.perf_counter() - start

    start = time.perf_counter()
    reranked = retriever.retrieve_hybrid(question, CONFIG.rerank_candidates, use_reranker=True)
    timings["rerank_s"] = time.perf_counter() - start

    dense_rank, _ = rank_of_document(dense, document_id)
    bm25_rank, _ = rank_of_document(sparse, document_id)
    fused_rank, _ = rank_of_document(fused, document_id)
    rerank_rank, rerank_score = rank_of_document(reranked, document_id)

    pool_top = reranked[0].score if reranked else None
    outranking = [
        {
            "rank": position,
            "document_id": item.chunk.document_id,
            "tier": item.chunk.source_tier,
            "section": item.chunk.section[:70],
            "score": round(float(item.score), 3),
            "is_new": item.chunk.document_id not in PRE_SCALE_DOCUMENTS,
        }
        for position, item in enumerate(reranked, start=1)
        if rerank_rank is None or position < rerank_rank
    ]

    return {
        "dense_rank": dense_rank,
        "bm25_rank": bm25_rank,
        "fused_rank": fused_rank,
        "rerank_rank": rerank_rank,
        "rerank_score": round(float(rerank_score), 3) if rerank_score is not None else None,
        "pool_top_score": round(float(pool_top), 3) if pool_top is not None else None,
        "in_pool": rerank_rank is not None,
        "in_final_top_k": rerank_rank is not None and rerank_rank <= CONFIG.final_top_k,
        "pool_clears_floor": pool_top is not None and pool_top >= CONFIG.pool_floor,
        "outranked_by": outranking[:6],
        "new_documents_outranking": sum(1 for o in outranking if o["is_new"]),
        "timings": {k: round(v, 4) for k, v in timings.items()},
    }


def classify(before: dict | None, after: dict) -> tuple[str, str | None]:
    """Return (verdict, failure_stage).

    Verdicts: regression | move | unchanged | improvement | no_baseline.
    """
    if not after["in_pool"]:
        # Attribute the loss to the first stage that lost it.
        if after["dense_rank"] is None and after["bm25_rank"] is None:
            stage = "candidate_pool_recall (absent from dense AND bm25)"
        elif after["fused_rank"] is None:
            stage = "fusion (present in a retriever, lost in RRF truncation)"
        else:
            stage = "reranker (fused, then ranked out of the candidate pool)"
        return "regression", stage
    if not after["pool_clears_floor"]:
        return "regression", "relevance_gate (pool top below POOL_FLOOR)"

    if before is None:
        return "no_baseline", None

    before_rank = before.get("dense_rank")
    before_score = before.get("rerank_score")
    after_rank = after["rerank_rank"]
    after_score = after["rerank_score"]

    if before_score is not None and after_score is not None:
        if after_score > before_score + 0.25 and after_rank == 1:
            return "improvement", None
    if after_rank == 1 and (before_rank in (None, 1)):
        return "unchanged", None
    return "move", None


PRE_SCALE_DOCUMENTS: set[str] = set()


def main() -> int:
    global PRE_SCALE_DOCUMENTS
    parser = argparse.ArgumentParser(
        description="Re-run the pre-scale questions against the scaled corpus"
    )
    parser.add_argument("--json", default="evaluation/results/scale_regression.json")
    parser.add_argument("--markdown", default="evaluation/results/SCALE_REGRESSION.md")
    parser.add_argument("--stop-threshold", type=float, default=10.0,
                        help="percent of regressed questions that triggers the "
                             "Part 4 stop condition (default 10)")
    args = parser.parse_args()

    baseline = load_baseline_sweep()
    PRE_SCALE_DOCUMENTS = load_pre_scale_documents()
    if not PRE_SCALE_DOCUMENTS:
        # Fall back to the documents the sweep itself names, so the script
        # still runs; "new document" then means "not one of the 24 probed".
        PRE_SCALE_DOCUMENTS = {document for _question, document in baseline}
        logger.warning(
            "No baseline ingestion manifest at %s; the 'new documents "
            "outranking' column falls back to the sweep's own documents.",
            BASELINE_MANIFEST,
        )

    print("=" * 118)
    print("  DomainRAG - Part 4 scale regression (retrieval only)")
    print("=" * 118)
    retriever = HybridRetriever.load(CONFIG)
    print(f"  Chunks in index   : {retriever.chunk_count:,}")
    print(f"  Baseline rows     : {len(baseline)} "
          f"(from {BASELINE_SWEEP.relative_to(CONFIG.project_root)})")
    print(f"  Pre-scale documents: {len(PRE_SCALE_DOCUMENTS)}")
    print(f"  rerank_candidates : {CONFIG.rerank_candidates}   "
          f"final_top_k: {CONFIG.final_top_k}   POOL_FLOOR: {CONFIG.pool_floor}")
    print("=" * 118)
    print()

    rows: list[dict] = []
    latencies: list[float] = []

    # ---------------------------------------------- A. the 24 coverage probes
    print("  A. COVERAGE SWEEP QUESTIONS (one per pre-scale document)")
    print()
    header = (f"  {'QUESTION':<52} {'EXPECTED DOC':<34} {'BEFORE':>7} {'AFTER':>7} "
              f"{'SCORE B':>8} {'SCORE A':>8}  VERDICT")
    print(header)
    print("  " + "-" * (len(header) - 2))

    for question, stem, tier in ONCOLOGY_TEST_SET:
        document_id = f"{tier}/{stem}"
        before = baseline.get((question, document_id))
        after = probe(retriever, question, document_id)
        verdict, stage = classify(before, after)
        latencies.append(sum(after["timings"].values()))
        rows.append({
            "set": "coverage",
            "question": question,
            "expected_document": document_id,
            "tier": tier,
            "before": {
                "dense_rank": (before or {}).get("dense_rank"),
                "bm25_rank": (before or {}).get("bm25_rank"),
                "rerank_score": (before or {}).get("rerank_score"),
                "survived_rerank": (before or {}).get("survived_rerank"),
                "cleared_threshold": (before or {}).get("cleared_threshold"),
            } if before else None,
            "after": after,
            "verdict": verdict,
            "failure_stage": stage,
        })
        before_rank = (before or {}).get("dense_rank")
        before_score = (before or {}).get("rerank_score")
        after_score = after["rerank_score"]
        cells = [
            str(before_rank) if before_rank is not None else "-",
            str(after["rerank_rank"]) if after["rerank_rank"] is not None else "LOST",
            f"{before_score:+.2f}" if before_score is not None else "-",
            f"{after_score:+.2f}" if after_score is not None else "-",
        ]
        print(
            f"  {question[:52]:<52} {document_id[:34]:<34} "
            f"{cells[0]:>7} {cells[1]:>7} {cells[2]:>8} {cells[3]:>8}"
            f"  {verdict.upper()}"
        )

    # ------------------------------------------- B. multi-factor questions
    print()
    print("  B. MULTI-FACTOR QUESTIONS (required sections still retrievable?)")
    print()
    multi_factor = load_multi_factor()
    print(f"  Ground truth: the documents that actually reached the prompt in the")
    print(f"  pre-scale run ({BASELINE_ONCOLOGY.name}), not the question definitions,")
    print(f"  which carry no retrieval ground truth.")
    print()
    print(f"  {'ID':<6} {'QUESTION':<56} {'BASELINE DOCS FOUND':>20} {'WORST RANK':>11}  VERDICT")
    print(f"  {'-' * 6} {'-' * 56} {'-' * 20} {'-' * 11}  {'-' * 12}")
    for entry in multi_factor:
        question = entry["question"]
        document_ids = entry.get("baseline_documents") or []
        found, missing = [], []
        probe_rows = []
        worst_rank = None
        for document_id in document_ids:
            after = probe(retriever, question, document_id)
            latencies.append(sum(after["timings"].values()))
            probe_rows.append({"document": document_id, "after": after})
            if after["in_pool"]:
                found.append(document_id)
                worst_rank = max(worst_rank or 0, after["rerank_rank"])
            else:
                missing.append(document_id)
        verdict = ("regression" if missing
                   else "unchanged" if document_ids else "no_baseline")
        rows.append({
            "set": "multi_factor",
            "id": entry.get("id"),
            "question": question,
            "expected_document": document_ids,
            "baseline_factor_passes": entry.get("baseline_factor_passes", []),
            "probes": probe_rows,
            "verdict": verdict,
            "failure_stage": "candidate_pool_recall" if missing else None,
            "missing": missing,
            "worst_rank": worst_rank,
        })
        print(f"  {str(entry.get('id'))[:6]:<6} {question[:56]:<56} "
              f"{f'{len(found)}/{len(document_ids)}':>20} "
              f"{(worst_rank if worst_rank is not None else '-'):>11}  "
              f"{verdict.upper()}")

    # ------------------------------------------ C. out-of-corpus questions
    print()
    print("  C. OUT-OF-CORPUS QUESTIONS (gate should still refuse)")
    print()
    out_of_corpus = load_out_of_corpus()
    print("  Each question's SUBJECT is also searched for in the indexed text, so")
    print("  that 'the gate admits it' can be separated from 'the corpus now")
    print("  covers it'. A corpus that grew to cover the old refusal set looks")
    print("  identical to a gate that broke, unless this is checked.")
    print()
    print(f"  {'QUESTION':<54} {'TOP SCORE':>10} {'CHUNKS ON TOPIC':>16}  VERDICT")
    print(f"  {'-' * 54} {'-' * 10} {'-' * 16}  {'-' * 34}")
    for entry in out_of_corpus:
        question = entry["question"]
        start = time.perf_counter()
        reranked = retriever.retrieve_hybrid(
            question, CONFIG.rerank_candidates, use_reranker=True
        )
        latencies.append(time.perf_counter() - start)
        top = reranked[0].score if reranked else None
        blocks = top is not None and top < CONFIG.pool_floor
        on_topic, examples = count_chunks_mentioning(entry.get("probe_terms", ()))
        still_absent = on_topic == 0

        if blocks:
            verdict = "gate_refuses"
            label = "REFUSES"
        elif still_absent:
            verdict = "gate_admits_and_subject_absent"
            label = "ADMITS - subject absent, prompt must catch it"
        elif on_topic < 0:
            verdict = "gate_admits_coverage_unknown"
            label = "ADMITS - coverage not checked"
        else:
            verdict = "no_longer_out_of_corpus"
            label = "NOT A REFUSAL TEST ANY MORE - corpus covers it"

        rows.append({
            "set": "out_of_corpus",
            "question": question,
            "why": entry.get("why"),
            "probe_terms": list(entry.get("probe_terms", ())),
            "chunks_mentioning_subject": on_topic,
            "example_documents_on_subject": examples,
            "subject_still_absent": still_absent,
            "top_score": round(float(top), 3) if top is not None else None,
            "gate_blocks": blocks,
            "top_document": reranked[0].chunk.document_id if reranked else None,
            "top_tier": reranked[0].chunk.source_tier if reranked else None,
            "verdict": verdict,
        })
        print(f"  {question[:54]:<54} "
              f"{(f'{top:+.2f}' if top is not None else '-'):>10} "
              f"{(on_topic if on_topic >= 0 else '?'):>16}  {label}")

    # --------------------------------------------------------------- summary
    comparable = [r for r in rows if r["set"] in ("coverage", "multi_factor")]
    regressions = [r for r in comparable if r["verdict"] == "regression"]
    rate = 100.0 * len(regressions) / len(comparable) if comparable else 0.0
    gate_refusals = sum(1 for r in rows if r["set"] == "out_of_corpus" and r["gate_blocks"])
    out_total = sum(1 for r in rows if r["set"] == "out_of_corpus")
    now_covered = sum(1 for r in rows
                      if r["set"] == "out_of_corpus"
                      and r["verdict"] == "no_longer_out_of_corpus")
    still_absent_admitted = sum(
        1 for r in rows if r["set"] == "out_of_corpus"
        and r["verdict"] == "gate_admits_and_subject_absent"
    )

    print()
    print("=" * 118)
    print("  SUMMARY")
    print("=" * 118)
    verdicts: dict[str, int] = {}
    for row in comparable:
        verdicts[row["verdict"]] = verdicts.get(row["verdict"], 0) + 1
    for verdict, count in sorted(verdicts.items()):
        print(f"  {verdict:<14} {count:>4}")
    print(f"  Regression rate : {len(regressions)}/{len(comparable)} = {rate:.1f}% "
          f"(stop condition: >{args.stop_threshold:.0f}%)")
    print(f"  Pre-scale out-of-corpus questions: {out_total}")
    print(f"    gate-only refusals                        : {gate_refusals}")
    print(f"    admitted, and the subject IS now in the corpus: {now_covered} "
          f"-> these have stopped being refusal tests")
    print(f"    admitted, and the subject is still ABSENT     : "
          f"{still_absent_admitted} -> the grounding prompt must catch these")
    if now_covered:
        print(f"  The pre-scale refusal set is therefore partly obsolete, which is "
              f"why Part 6 builds a NEW unanswerable set with absence verified "
              f"by search.")
    print(f"  Retrieval latency over {len(latencies)} probes: "
          f"{summarise_latencies(latencies)}")
    if regressions:
        print()
        print("  REGRESSIONS (each one, with the stage that lost it):")
        for row in regressions:
            print(f"    - {row['question'][:78]}")
            print(f"        expected : {row['expected_document']}")
            print(f"        stage    : {row['failure_stage']}")
            if row["set"] == "coverage":
                for item in row["after"]["outranked_by"][:3]:
                    print(f"        outranked by [{item['rank']}] {item['document_id'][:56]} "
                          f"({item['tier']}, {item['score']:+.2f})")

    stop_hit = rate > args.stop_threshold
    print()
    print(f"  STOP CONDITION {'TRIGGERED' if stop_hit else 'not triggered'}: "
          f"{rate:.1f}% regressed")
    print("=" * 118)

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "chunks_in_index": retriever.chunk_count,
        "config": {
            "vector_top_k": CONFIG.vector_top_k,
            "bm25_top_k": CONFIG.bm25_top_k,
            "rerank_candidates": CONFIG.rerank_candidates,
            "final_top_k": CONFIG.final_top_k,
            "pool_floor": CONFIG.pool_floor,
            "relative_margin": CONFIG.relative_margin,
            "tier_relevance_threshold": CONFIG.tier_relevance_threshold,
        },
        "counts": {
            "comparable_questions": len(comparable),
            "regressions": len(regressions),
            "regression_rate_percent": round(rate, 2),
            "stop_condition_threshold_percent": args.stop_threshold,
            "stop_condition_triggered": stop_hit,
            "verdicts": verdicts,
            "out_of_corpus_total": out_total,
            "out_of_corpus_gate_refusals": gate_refusals,
            "out_of_corpus_now_covered_by_corpus": now_covered,
            "out_of_corpus_admitted_while_absent": still_absent_admitted,
        },
        "latency": summarise_latencies(latencies),
        "rows": rows,
    }
    out = Path(args.json)
    if not out.is_absolute():
        out = CONFIG.project_root / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"  Written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
