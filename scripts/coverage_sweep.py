"""
Retrieval coverage sweep: is every document reachable by a direct question?

    python scripts/coverage_sweep.py
    python scripts/coverage_sweep.py --no-llm      # skip generation, retrieval only
    python scripts/coverage_sweep.py --interval 8  # pacing between API calls

One question per document, asking about that document's own subject. Each is run
through the FULL pipeline and instrumented at every stage, so a failure can be
attributed to a stage rather than guessed at:

    dense candidates -> BM25 candidates -> RRF -> rerank -> tier gate -> citation

This finds retrieval gaps systematically. The alternative is finding them one at
a time by hand, which is how the Lisinopril bug in step 10 surfaced.

REPORT ONLY - this script changes nothing. Costs one API call per question
unless --no-llm is passed.

A NOTE ON WHICH THRESHOLD `threshold_margin` USES
-------------------------------------------------
There are two gates. RELEVANCE_THRESHOLD (-6.0) decides whether to answer at
all; TIER_RELEVANCE_THRESHOLD (-3.0) decides whether a tier's content reaches
the prompt. The second is the one that actually determines whether a document
can be cited, so `threshold_margin` is measured against it. The margin against
the global gate is recorded in the JSON as `global_threshold_margin`.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import setup_logging
from src.pipeline import RAGPipeline
from src.vector_index import IndexNotBuiltError

configure_stdout()
LOG_PATH = setup_logging()

RESULTS_DIR = CONFIG.project_root / "evaluation" / "results"

# A "marginal pass" is one that would plausibly flip on a rephrasing.
MARGINAL_MARGIN = 1.0

# (question, expected document stem). Stems are matched as substrings of the
# real filename, so "albuterol_sulfate" resolves to
# "albuterol_sulfate_inhalation" and "common_cold" to "common_cold_vs_flu".
# One direct question per document of the ONCOLOGY corpus (the default).
# Patient questions use plain language, professional questions use the
# professional summary's own vocabulary (Gleason, AJCC TNM, International
# Prognostic Score), so each targets the version that actually carries it.
# Every subject was checked to survive the PDQ cleaner's word budget before it
# was written - a "failure" caused by asking about trimmed content would be the
# test's fault, not retrieval's.
ONCOLOGY_TEST_SET: list[tuple[str, str, str]] = [
    # ---------------------------------------------- patient_facing (PDQ patient)
    ("What are the signs and symptoms of acute myeloid leukemia?", "acute_myeloid_leukemia", "patient_facing"),
    # NCI cancer.gov successor pages, not PDQ - see scripts/fetch_pdq.py.
    ("What are the symptoms of breast cancer?", "breast_cancer", "patient_facing"),
    ("What tests are used to diagnose colon cancer?", "colon_cancer", "patient_facing"),
    ("What are the signs of Hodgkin lymphoma?", "hodgkin_lymphoma", "patient_facing"),
    ("What are the warning signs of melanoma?", "melanoma", "patient_facing"),
    ("What is the main risk factor for non-small cell lung cancer?", "non_small_cell_lung_cancer", "patient_facing"),
    ("What are the signs of pancreatic cancer?", "pancreatic_cancer", "patient_facing"),
    ("What tests are used to check for prostate cancer?", "prostate_cancer", "patient_facing"),
    # ---------------------------------- clinical_reference (PDQ health professional)
    ("What is the histopathological classification of breast cancer?", "breast_cancer", "clinical_reference"),
    ("What are the prognostic factors in non-small cell lung cancer?", "non_small_cell_lung_cancer", "clinical_reference"),
    ("How is colon cancer staged under the AJCC TNM system?", "colon_cancer", "clinical_reference"),
    ("What is the Gleason score in prostate cancer?", "prostate_cancer", "clinical_reference"),
    ("How is acute myeloid leukemia classified?", "acute_myeloid_leukemia", "clinical_reference"),
    ("What is the International Prognostic Score in Hodgkin lymphoma?", "hodgkin_lymphoma", "clinical_reference"),
    ("What is the role of surgical resection in pancreatic cancer?", "pancreatic_cancer", "clinical_reference"),
    ("What are the prognostic factors for cutaneous melanoma?", "melanoma", "clinical_reference"),
    # ----------------------------------------- wikipedia_general (oncology concepts)
    ("What is a cancer biomarker?", "cancer_biomarker", "wikipedia_general"),
    ("How does cancer immunotherapy work?", "cancer_immunotherapy", "wikipedia_general"),
    ("What is cancer staging?", "cancer_staging", "wikipedia_general"),
    ("How does chemotherapy work?", "chemotherapy", "wikipedia_general"),
    ("What is metastasis?", "metastasis", "wikipedia_general"),
    ("What is oncology?", "oncology", "wikipedia_general"),
    ("How does radiation therapy work?", "radiation_therapy", "wikipedia_general"),
    ("What is targeted therapy?", "targeted_therapy", "wikipedia_general"),
]

# The archived general-medical v1 corpus's 28-question sweep, kept so its
# results stay reproducible. Run with --test-set general_medical_v1 and
# DOCUMENTS_DIR pointing at data/documents/archived/general_medical_v1.
GENERAL_MEDICAL_V1_TEST_SET: list[tuple[str, str, str]] = [
    # ---------------------------------------------------- clinical_reference
    ("What medication is used to treat asthma attacks?", "albuterol_sulfate", "clinical_reference"),
    ("What are the side effects of amoxicillin?", "amoxicillin", "clinical_reference"),
    ("What drug is used to lower cholesterol?", "atorvastatin", "clinical_reference"),
    ("What are the contraindications for ibuprofen?", "ibuprofen", "clinical_reference"),
    ("What medication is used to treat high blood pressure?", "lisinopril", "clinical_reference"),
    ("What is the boxed warning for metformin?", "metformin_hydrochloride", "clinical_reference"),
    ("What drug treats acid reflux?", "omeprazole", "clinical_reference"),
    ("What medication is used for anxiety or depression?", "sertraline", "clinical_reference"),
    ("What is used to treat a migraine attack?", "sumatriptan", "clinical_reference"),
    # -------------------------------------------------------- patient_facing
    ("What are the symptoms of an anxiety disorder?", "anxiety_disorder", "patient_facing"),
    ("What triggers asthma symptoms?", "asthma", "patient_facing"),
    ("What's the difference between a cold and the flu?", "common_cold", "patient_facing"),
    ("What causes GERD?", "gerd_acid_reflux", "patient_facing"),
    ("What are the risk factors for high blood pressure?", "hypertension", "patient_facing"),
    ("What causes chronic low back pain?", "low_back_pain", "patient_facing"),
    ("What are common migraine triggers?", "migraine", "patient_facing"),
    ("What are the symptoms of seasonal allergies?", "seasonal_allergies", "patient_facing"),
    ("What are the complications of untreated type 2 diabetes?", "type_2_diabetes", "patient_facing"),
    # ----------------------------------------------------- wikipedia_general
    ("What is antimicrobial resistance?", "antimicrobial_resistance", "wikipedia_general"),
    ("What is cardiovascular disease?", "cardiovascular_disease", "wikipedia_general"),
    ("What does epidemiology study?", "epidemiology", "wikipedia_general"),
    ("What are the general health benefits of exercise?", "exercise", "wikipedia_general"),
    ("What is human nutrition?", "human_nutrition", "wikipedia_general"),
    ("How does the immune system work?", "immune_system", "wikipedia_general"),
    ("What is mental health?", "mental_health", "wikipedia_general"),
    ("What is preventive healthcare?", "preventive_healthcare", "wikipedia_general"),
    ("What is public health?", "public_health", "wikipedia_general"),
    ("How do vaccines work?", "vaccine", "wikipedia_general"),
]


TEST_SETS = {
    "oncology": ONCOLOGY_TEST_SET,
    "general_medical_v1": GENERAL_MEDICAL_V1_TEST_SET,
}
TEST_SET = ONCOLOGY_TEST_SET


def rule(char: str = "=") -> str:
    return char * 118


def resolve_documents(retriever: HybridRetriever) -> dict[tuple[str, str], str]:
    """Map each (tier, stem) to a real document_id, refusing anything ambiguous.

    Keyed by TIER as well as stem: the oncology corpus deliberately gives a
    cancer's patient and professional summaries the same filename, so a stem
    alone ("colon_cancer") names two documents.
    """
    all_ids = sorted({c.document_id for c in retriever.vector_index.chunks})
    resolved: dict[tuple[str, str], str] = {}
    for _q, stem, tier in TEST_SET:
        in_tier = [d for d in all_ids if d.startswith(f"{tier}/")]
        # EXACT first. A substring match made the stem
        # "acute_myeloid_leukemia" resolve to both
        # `patient_facing/acute_myeloid_leukemia` and
        # `patient_facing/mplus_acute_myeloid_leukemia`, so the sweep refused
        # to run - correctly, but the ambiguity was the resolver's: the two
        # documents have different names, and one contains the other only
        # because MedlinePlus documents carry an `mplus_` prefix.
        exact = [d for d in in_tier if d.split("/", 1)[1] == stem]
        matches = exact or [d for d in in_tier if stem in d.split("/", 1)[1]]
        if len(matches) != 1:
            raise ValueError(
                f"Test stem {tier}/{stem!r} resolved to {matches} - expected "
                "exactly one. Name the document exactly in the test set; a "
                "resolver that guessed between two would measure recall "
                "against the wrong one."
            )
        resolved[(tier, stem)] = matches[0]
    return resolved


def first_rank(hits: list, document_id: str) -> int | None:
    """1-based rank of the first chunk from `document_id`, or None."""
    for index, item in enumerate(hits, start=1):
        if item.chunk.document_id == document_id:
            return index
    return None


def best_score(items: list, document_id: str) -> float | None:
    scores = [
        (i.rerank_score if i.rerank_score is not None else i.score)
        for i in items if i.chunk.document_id == document_id
    ]
    return max(scores) if scores else None


def classify_failure(row: dict) -> str:
    """Attribute a failure to a stage, matching step 10's diagnosis categories."""
    if not row["in_dense_candidates"] and not row["in_bm25_candidates"]:
        return "CANDIDATE stage - neither retriever surfaced it (recall problem)"
    if not row["survived_rerank"]:
        return "RERANK stage - reached candidates but was out-scored (reranking problem)"
    if not row["cleared_threshold"]:
        return "GATE stage - survived reranking but scored below the tier threshold"
    return "GENERATION stage - reached the prompt but the model did not cite it"


def main() -> int:
    parser = argparse.ArgumentParser(description="Retrieval coverage sweep")
    parser.add_argument("--no-llm", action="store_true",
                        help="skip generation; report retrieval stages only")
    parser.add_argument("--interval", type=float, default=7.0,
                        help="seconds between API calls (free-tier pacing)")
    parser.add_argument("--test-set", choices=sorted(TEST_SETS), default="oncology",
                        help="which corpus's questions to run (default: oncology)")
    args = parser.parse_args()
    global TEST_SET
    TEST_SET = TEST_SETS[args.test_set]
    started_at = datetime.now(timezone.utc)

    print()
    print(rule())
    print("  DomainRAG - Retrieval Coverage Sweep")
    print(rule())

    try:
        retriever = HybridRetriever.load(CONFIG)
    except (IndexNotBuiltError, RuntimeError) as exc:
        print(f"\n  ERROR: {exc}")
        return 1

    documents = resolve_documents(retriever)
    pipeline = RAGPipeline(retriever=retriever, config=CONFIG)
    pipeline.warm_up()

    use_llm = not args.no_llm and pipeline.provider.is_available() \
        and pipeline.provider.name != "none"
    if args.no_llm:
        print("  --no-llm: retrieval stages only; cited_in_answer will be n/a.")
    elif not use_llm:
        print("  No LLM key configured; cited_in_answer will be n/a.")

    print(f"  Questions            : {len(TEST_SET)} (one per document)")
    print(f"  Documents in corpus  : {len({c.document_id for c in retriever.vector_index.chunks})}")
    print(f"  vector_top_k/bm25    : {CONFIG.vector_top_k} / {CONFIG.bm25_top_k}")
    print(f"  Gates                : POOL_FLOOR {CONFIG.pool_floor:+.2f} (answer at all), "
          f"RELATIVE_MARGIN {CONFIG.relative_margin:.1f} / ABSOLUTE_FLOOR {CONFIG.absolute_floor:+.2f}")
    print(f"  Test set             : {args.test_set} ({len(TEST_SET)} questions)")
    print(rule())
    print()

    rows: list[dict] = []
    for index, (question, stem, tier) in enumerate(TEST_SET, start=1):
        document_id = documents[(tier, stem)]

        dense = retriever.retrieve_vector(question, CONFIG.vector_top_k)
        sparse = retriever.retrieve_bm25(question, CONFIG.bm25_top_k)
        dense_rank = first_rank(dense, document_id)
        bm25_rank = first_rank(sparse, document_id)

        if use_llm and index > 1:
            time.sleep(args.interval)
        answer = pipeline.answer(question)

        # `answer.retrieved` is post-tier-selection: what actually reached the prompt.
        rerank_score = best_score(answer.retrieved, document_id)
        survived = rerank_score is not None

        # If the tier gate dropped it, recover its score from the full pool so
        # the near-miss margin is still visible.
        if not survived:
            full = retriever.retrieve(question, method="hybrid_rerank",
                                      top_k=CONFIG.rerank_candidates)
            pool_score = best_score(full, document_id)
        else:
            pool_score = rerank_score

        margin = (pool_score - CONFIG.tier_relevance_threshold
                  if pool_score is not None else None)
        cleared = bool(pool_score is not None
                       and pool_score >= CONFIG.tier_relevance_threshold)

        cited = None
        if use_llm and answer.citations is not None:
            cited = any(c.chunk_id.startswith(document_id + "::")
                        for c in answer.citations.cited)
        elif use_llm:
            cited = False

        row = {
            "question": question,
            "document": document_id,
            "tier": tier,
            "in_dense_candidates": dense_rank is not None,
            "dense_rank": dense_rank,
            "in_bm25_candidates": bm25_rank is not None,
            "bm25_rank": bm25_rank,
            "survived_rerank": survived,
            "rerank_score": round(pool_score, 3) if pool_score is not None else None,
            "threshold_margin": round(margin, 3) if margin is not None else None,
            "global_threshold_margin": (
                round(pool_score - CONFIG.relevance_threshold, 3)
                if pool_score is not None else None
            ),
            "cleared_threshold": cleared,
            "cited_in_answer": cited,
            "verdict": answer.error or ("generated" if answer.generated else "no_answer"),
            "sections_included": list(answer.sections_included),
        }
        row["pass"] = bool(cited) if use_llm else bool(survived and cleared)
        row["failure_stage"] = None if row["pass"] else classify_failure(row)
        row["marginal"] = bool(
            row["pass"] and margin is not None and margin < MARGINAL_MARGIN
        )
        rows.append(row)

        flag = "PASS" if row["pass"] else "FAIL"
        if row["marginal"]:
            flag = "PASS*"
        print(f"  [{index:>2}/{len(TEST_SET)}] {flag:<5} {stem:<26} "
              f"dense={str(dense_rank or '-'):>3} bm25={str(bm25_rank or '-'):>3} "
              f"rerank={row['rerank_score'] if row['rerank_score'] is not None else 'n/a':>7} "
              f"margin={row['threshold_margin'] if margin is not None else 'n/a':>7}")

    print_table(rows, use_llm)
    summary = print_summary(rows, use_llm)

    payload = {
        "generated_at": started_at.isoformat(),
        "config": {
            "vector_top_k": CONFIG.vector_top_k,
            "bm25_top_k": CONFIG.bm25_top_k,
            "rerank_candidates": CONFIG.rerank_candidates,
            "relevance_threshold": CONFIG.relevance_threshold,
            "tier_relevance_threshold": CONFIG.tier_relevance_threshold,
            "marginal_margin": MARGINAL_MARGIN,
            "llm_used": use_llm,
        },
        "summary": summary,
        "rows": rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "coverage_sweep.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8")
    write_markdown(payload, RESULTS_DIR / "coverage_sweep.md")

    print(f"\n  JSON     : {RESULTS_DIR / 'coverage_sweep.json'}")
    print(f"  Markdown : {RESULTS_DIR / 'coverage_sweep.md'}")
    print(rule())
    print()
    return 0


def print_table(rows: list[dict], use_llm: bool) -> None:
    print()
    print(rule())
    print("  COVERAGE TABLE")
    print(rule())
    header = (f"  {'DOCUMENT':<30} {'DENSE':>7} {'BM25':>6} {'RERANK':>8} "
              f"{'SCORE':>8} {'MARGIN':>8} {'CITED':>6}  RESULT")
    print(header)
    print(f"  {'-'*30} {'-'*7} {'-'*6} {'-'*8} {'-'*8} {'-'*8} {'-'*6}  {'-'*12}")
    for row in rows:
        result = "PASS" if row["pass"] else "FAIL"
        if row["marginal"]:
            result = "PASS (marginal)"
        # Cells are built first: an f-string expression cannot contain a
        # backslash, so nested quoting has to happen outside the literal.
        name = row["document"].split("/")[1][:30]
        dense = ("r%d" % row["dense_rank"]) if row["dense_rank"] else "no"
        bm25 = ("r%d" % row["bm25_rank"]) if row["bm25_rank"] else "no"
        survived = "yes" if row["survived_rerank"] else "no"
        score = ("%+.2f" % row["rerank_score"]) if row["rerank_score"] is not None else "n/a"
        margin = ("%+.2f" % row["threshold_margin"]) if row["threshold_margin"] is not None else "n/a"
        cited = "yes" if row["cited_in_answer"] else ("no" if use_llm else "n/a")
        print(
            f"  {name:<30} {dense:>7} {bm25:>6} {survived:>8} "
            f"{score:>8} {margin:>8} {cited:>6}  {result}"
        )


def print_summary(rows: list[dict], use_llm: bool) -> dict:
    passed = [r for r in rows if r["pass"]]
    failed = [r for r in rows if not r["pass"]]
    marginal = [r for r in rows if r["marginal"]]

    print()
    print(rule())
    print(f"  SUMMARY: {len(passed)}/{len(rows)} passed"
          + ("" if use_llm else "  (retrieval-only: pass = reached prompt and cleared gate)"))
    print(rule())

    by_tier: dict[str, dict] = {}
    for row in rows:
        t = by_tier.setdefault(row["tier"], {"n": 0, "pass": 0, "marginal": 0})
        t["n"] += 1
        t["pass"] += int(row["pass"])
        t["marginal"] += int(row["marginal"])
    print(f"  {'TIER':<22} {'PASS':>8} {'MARGINAL':>10}")
    for tier, t in by_tier.items():
        print(f"  {tier:<22} {t['pass']}/{t['n']:<6} {t['marginal']:>10}")

    if marginal:
        print()
        print(f"  MARGINAL PASSES (margin < {MARGINAL_MARGIN}) - likely to flip on rephrasing:")
        for row in sorted(marginal, key=lambda r: r["threshold_margin"]):
            print(f"    {row['threshold_margin']:+.2f}  {row['document']:<46} "
                  f"score {row['rerank_score']:+.2f}")
            print(f"           \"{row['question']}\"")

    if failed:
        print()
        print("  FAILURES, by stage:")
        for row in failed:
            print(f"    {row['document']:<46} {row['failure_stage']}")
            print(f"           \"{row['question']}\"")
            print(f"           dense={row['dense_rank']} bm25={row['bm25_rank']} "
                  f"score={row['rerank_score']} margin={row['threshold_margin']}")
    else:
        print("\n  No failures.")

    stage_counts: dict[str, int] = {}
    for row in failed:
        key = row["failure_stage"].split(" - ")[0]
        stage_counts[key] = stage_counts.get(key, 0) + 1

    return {
        "total": len(rows),
        "passed": len(passed),
        "failed": len(failed),
        "marginal": len(marginal),
        "by_tier": by_tier,
        "failure_stages": stage_counts,
        "marginal_documents": [r["document"] for r in marginal],
        "failed_documents": [r["document"] for r in failed],
    }


def write_markdown(payload: dict, path: Path) -> None:
    rows, summary = payload["rows"], payload["summary"]
    lines: list[str] = []
    add = lines.append

    add("# Retrieval Coverage Sweep")
    add("")
    add(f"Generated: {payload['generated_at']}")
    add("")
    add(f"One question per document, {summary['total']} documents. Each runs the "
        "full pipeline (dense -> BM25 -> RRF -> rerank -> tier gate -> citation).")
    add("")
    add(f"- **{summary['passed']}/{summary['total']} passed**"
        f"  ({summary['marginal']} of them marginal)")
    add(f"- Tier threshold: {payload['config']['tier_relevance_threshold']:+.2f} "
        f"(global gate {payload['config']['relevance_threshold']:+.2f})")
    add(f"- `threshold_margin` = rerank score minus the **tier** threshold, "
        "which is the gate that decides whether a document can be cited.")
    add("")

    add("| Document | Tier | Dense | BM25 | Survived rerank | Rerank score | Margin | Cited | Result |")
    add("| --- | --- | ---: | ---: | :-: | ---: | ---: | :-: | --- |")
    for r in rows:
        result = "PASS" if r["pass"] else "**FAIL**"
        if r["marginal"]:
            result = "PASS *(marginal)*"
        name = r["document"].split("/")[1]
        dense = ("r%d" % r["dense_rank"]) if r["dense_rank"] else "no"
        bm25 = ("r%d" % r["bm25_rank"]) if r["bm25_rank"] else "no"
        survived = "yes" if r["survived_rerank"] else "no"
        score = ("%+.2f" % r["rerank_score"]) if r["rerank_score"] is not None else "n/a"
        margin = ("%+.2f" % r["threshold_margin"]) if r["threshold_margin"] is not None else "n/a"
        cited = "yes" if r["cited_in_answer"] else (
            "no" if payload["config"]["llm_used"] else "n/a")
        add(
            f"| `{name}` | {r['tier']} | {dense} | {bm25} | {survived} "
            f"| {score} | {margin} | {cited} | {result} |"
        )
    add("")

    add("## By tier")
    add("")
    add("| Tier | Passed | Marginal |")
    add("| --- | ---: | ---: |")
    for tier, t in summary["by_tier"].items():
        add(f"| {tier} | {t['pass']}/{t['n']} | {t['marginal']} |")
    add("")

    marginal = [r for r in rows if r["marginal"]]
    if marginal:
        add(f"## Marginal passes (margin < {payload['config']['marginal_margin']})")
        add("")
        add("These cleared the gate but by a small enough amount that a rephrasing "
            "could flip them.")
        add("")
        add("| Document | Score | Margin | Question |")
        add("| --- | ---: | ---: | --- |")
        for r in sorted(marginal, key=lambda x: x["threshold_margin"]):
            add(f"| `{r['document'].split('/')[1]}` | {r['rerank_score']:+.2f} "
                f"| {r['threshold_margin']:+.2f} | {r['question']} |")
        add("")

    failed = [r for r in rows if not r["pass"]]
    if failed:
        add("## Failures, by stage")
        add("")
        add("| Document | Stage | Dense | BM25 | Score | Question |")
        add("| --- | --- | ---: | ---: | ---: | --- |")
        for r in failed:
            add(f"| `{r['document'].split('/')[1]}` | {r['failure_stage']} "
                f"| {r['dense_rank'] or 'no'} | {r['bm25_rank'] or 'no'} "
                f"| {r['rerank_score'] if r['rerank_score'] is not None else 'n/a'} "
                f"| {r['question']} |")
        add("")
    else:
        add("## Failures")
        add("")
        add("None.")
        add("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
