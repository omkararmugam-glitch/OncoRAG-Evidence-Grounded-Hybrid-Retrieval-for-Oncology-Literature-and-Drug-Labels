"""
Does query decomposition actually fix intra-document section selection?

    python scripts/decomposition_eval.py
    python scripts/decomposition_eval.py --save evaluation/results/decomposition.json

THE CLAIM UNDER TEST
--------------------
Step 14 measured a specific, narrow failure: on questions bundling several
sub-intents, the reranker finds the right DOCUMENT but the wrong SECTION of it.
Single-intent questions passed 8/8; bundled ones passed 6/8. The diagnosis was
score dilution - a cross-encoder emits one logit for the whole query, so a
passage that shallowly matches four sub-intents outranks one that answers a
single sub-intent exactly.

Query decomposition targets exactly that. This script measures whether it
works, by running the SAME `required_sections` assertions with decomposition
off and on, over the same questions, in one process.

NO API CALLS. The assertions are about which chunks reach the prompt, not about
what the model writes with them, so the pipeline runs with the null provider.
Generation fails cleanly and `context.blocks` is still populated - which is the
thing being measured.

WHAT "PASS" MEANS HERE. Stricter than in evaluate.py. There, the assertion is
checked against the top-k RETRIEVED chunks; here it is checked against the
blocks that actually reached the PROMPT, after the gate, tier selection and the
merge. A chunk that was retrieved but gated out cannot be cited, so it should
not count as a pass.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import CONFIG, configure_stdout
from src.evaluation import load_eval_set, mean, save_json
from src.hybrid_retrieval import HybridRetriever
from src.llm_provider import NullProvider
from src.logging_config import setup_logging
from src.pipeline import RAGPipeline
from src.vector_index import IndexNotBuiltError

WIDTH = 100

# The step-4 fragility stress test, persisted here because the original run
# never saved its phrasings. Only the ORIGINAL (coverage-sweep) wording and the
# recorded FAILING wording survive in SUMMARY.md; the third wording per
# document was not written down and is not reconstructed - inventing it would
# make the comparison look more complete than it is.
#
# The last entry per document is NEW and deliberately bundled, so the stress
# set also contains one case where decomposition actually runs.
STRESS_SET: list[tuple[str, str, str]] = [
    ("omeprazole", "original", "What drug treats acid reflux?"),
    ("omeprazole", "recorded failure", "Name a treatment for heartburn"),
    ("omeprazole", "bundled (new)", "What causes heartburn and which drug treats it?"),
    ("albuterol_sulfate_inhalation", "original", "What medication is used to treat asthma attacks?"),
    ("albuterol_sulfate_inhalation", "recorded failure", "What drug opens the airways quickly?"),
    ("albuterol_sulfate_inhalation", "bundled (new)", "What triggers asthma attacks and what drug opens the airways quickly?"),
]

configure_stdout()
LOG_PATH = setup_logging()


def rule(char: str = "=") -> str:
    return char * WIDTH


def section_assertion_passes(answer, question: dict) -> tuple[bool, list[str]]:
    """Did a chunk from the required document AND section reach the prompt?"""
    required = question.get("required_sections") or {}
    sections_seen: list[str] = []
    all_ok = True

    for document_id, prefixes in required.items():
        wanted = tuple(p.lower() for p in prefixes)
        found = sorted(
            block.section
            for block in answer.context.blocks
            if block.document_id == document_id
        )
        sections_seen.extend(found)
        if not any(s.lower().startswith(wanted) for s in found):
            all_ok = False

    return all_ok, sorted(set(sections_seen))


def run_variant(pipeline: RAGPipeline, questions: list[dict], enabled: bool) -> dict:
    """Run every assertion question under one decomposition setting."""
    pipeline.config = replace(CONFIG, use_query_decomposition=enabled)
    rows: list[dict] = []

    for question in questions:
        started = time.perf_counter()
        answer = pipeline.answer(question["question"])
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        passed, sections = section_assertion_passes(answer, question)

        rows.append({
            "id": question["id"],
            "intent_group": question.get("intent_group", "unlabelled"),
            "question": question["question"],
            "passed": passed,
            "sections_in_prompt": sections,
            "decomposed": answer.was_decomposed,
            "n_sub_questions": (
                len(answer.decomposition.sub_questions) if answer.decomposition else 0
            ),
            "sub_questions": [
                {
                    "display": s.sub_question.text,
                    "query": s.sub_question.query,
                    "anchored": bool(s.sub_question.anchor),
                    "top_score": s.top_score,
                    "gated_out": s.gated_out,
                    "kept": len(s.selected),
                }
                for s in answer.sub_retrievals
            ],
            "context_blocks": len(answer.context.blocks),
            "ms": elapsed_ms,
        })

    return {"enabled": enabled, "rows": rows}


def run_refusals(pipeline: RAGPipeline, questions: list[dict], enabled: bool) -> list[dict]:
    """Which unanswerable questions does the GATE refuse, in code?

    This is the code-level half of refusal only. The other half - the grounding
    prompt declining on its own - needs an API call per question and is
    measured by `evaluate.py --abstention`; decomposition cannot change the
    prompt's refusal instruction, only which chunks reach it.
    """
    pipeline.config = replace(CONFIG, use_query_decomposition=enabled)
    rows = []
    for question in questions:
        answer = pipeline.answer(question["question"])
        rows.append({
            "id": question["id"],
            "question": question["question"],
            "gate_refused": answer.error == "relevance_gate",
            "decomposed": answer.was_decomposed,
            "gate_score": answer.gate_score,
        })
    return rows


def run_stress(pipeline: RAGPipeline, enabled: bool) -> list[dict]:
    """Is the target document still in the prompt under each wording?"""
    pipeline.config = replace(CONFIG, use_query_decomposition=enabled)
    rows = []
    for stem, kind, question in STRESS_SET:
        answer = pipeline.answer(question)
        target = f"clinical_reference/{stem}"
        in_prompt = any(b.document_id == target for b in answer.context.blocks)
        # Best score the target document achieved in whichever pass saw it.
        best = None
        pools = (
            [s.selected for s in answer.sub_retrievals]
            if answer.sub_retrievals else [answer.retrieved]
        )
        for pool in pools:
            for item in pool:
                if item.chunk.document_id == target and item.rerank_score is not None:
                    best = item.rerank_score if best is None else max(best, item.rerank_score)
        rows.append({
            "document": stem, "kind": kind, "question": question,
            "in_prompt": in_prompt, "decomposed": answer.was_decomposed,
            "target_best_score": best,
            "sub_questions": [s.sub_question.query for s in answer.sub_retrievals],
        })
    return rows


def rate(rows: list[dict], group: str | None = None) -> tuple[int, int]:
    subset = [r for r in rows if group is None or r["intent_group"] == group]
    return sum(1 for r in subset if r["passed"]), len(subset)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Before/after measurement for query decomposition"
    )
    parser.add_argument("--save", type=str, default=None, help="write JSON results")
    args = parser.parse_args()

    all_questions = load_eval_set()
    questions = [q for q in all_questions if q.get("required_sections")]
    unanswerable = [q for q in all_questions if not q["answerable"]]
    if not questions:
        print("No questions carry required_sections assertions.")
        return 1

    print(rule())
    print("  Query decomposition - section-selection before/after")
    print(rule())
    print(f"  Questions with section assertions : {len(questions)}")
    print(f"  Provider                          : null (no API calls)")
    print(f"  Max sub-questions                 : {CONFIG.decomposition_max_sub_questions}")
    print(f"  Topic anchoring                   : on, <= "
          f"{CONFIG.decomposition_anchor_max_words} words")
    print(rule())
    print()

    try:
        retriever = HybridRetriever.load(CONFIG)
    except IndexNotBuiltError as exc:
        print(f"  ERROR: {exc}")
        return 1

    pipeline = RAGPipeline(retriever=retriever, provider=NullProvider(CONFIG))
    # Without this the first question of the first variant pays the model
    # load (~3 s) and the latency comparison measures startup, not the layer.
    pipeline.warm_up()

    print("  Running with decomposition OFF ...")
    off = run_variant(pipeline, questions, enabled=False)
    print("  Running with decomposition ON  ...")
    on = run_variant(pipeline, questions, enabled=True)

    off_by_id = {r["id"]: r for r in off["rows"]}
    on_by_id = {r["id"]: r for r in on["rows"]}

    print()
    print(rule())
    print("  PER-QUESTION RESULT")
    print(rule("-"))
    print(f"  {'ID':<6} {'GROUP':<16} {'OFF':<6} {'ON':<6} {'PARTS':>5}  VERDICT")
    print(f"  {'-' * 6} {'-' * 16} {'-' * 6} {'-' * 6} {'-' * 5}  {'-' * 30}")

    fixed, broken, unchanged = [], [], []
    for question in questions:
        qid = question["id"]
        a, b = off_by_id[qid], on_by_id[qid]
        if b["passed"] and not a["passed"]:
            verdict, bucket = "FIXED by decomposition", fixed
        elif a["passed"] and not b["passed"]:
            verdict, bucket = "REGRESSED", broken
        else:
            verdict, bucket = ("still passing" if a["passed"] else "still failing"), unchanged
        bucket.append(qid)
        print(f"  {qid:<6} {a['intent_group']:<16} "
              f"{'PASS' if a['passed'] else 'FAIL':<6} "
              f"{'PASS' if b['passed'] else 'FAIL':<6} "
              f"{b['n_sub_questions'] or 1:>5}  {verdict}")

    print()
    print(rule())
    print("  SECTION-SELECTION SUCCESS RATE")
    print(rule("-"))
    print(f"  {'GROUP':<20} {'DECOMPOSITION OFF':>20} {'DECOMPOSITION ON':>20}")
    print(f"  {'-' * 20} {'-' * 20} {'-' * 20}")
    for group in ("control_single", "bundled_multi", None):
        label = group or "ALL"
        off_hit, off_n = rate(off["rows"], group)
        on_hit, on_n = rate(on["rows"], group)
        if not off_n:
            continue
        print(f"  {label:<20} {f'{off_hit}/{off_n} ({off_hit / off_n:.0%})':>20} "
              f"{f'{on_hit}/{on_n} ({on_hit / on_n:.0%})':>20}")

    print()
    if fixed:
        print(f"  FIXED     : {', '.join(fixed)}")
    if broken:
        print(f"  REGRESSED : {', '.join(broken)}   <-- must be empty")
    still_failing = [q for q in unchanged if not off_by_id[q]["passed"]]
    if still_failing:
        print(f"  STILL FAILING: {', '.join(still_failing)}")

    # ---- cost -------------------------------------------------------------
    print()
    print(rule())
    print("  COST OF THE LAYER")
    print(rule("-"))
    single_off = [r for r in off["rows"] if not on_by_id[r["id"]]["decomposed"]]
    single_on = [on_by_id[r["id"]] for r in single_off]
    multi_on = [r for r in on["rows"] if r["decomposed"]]
    multi_off = [off_by_id[r["id"]] for r in multi_on]

    if single_off:
        print(f"  Single-intent questions ({len(single_off)}): "
              f"{mean([r['ms'] for r in single_off]):.0f} ms off -> "
              f"{mean([r['ms'] for r in single_on]):.0f} ms on "
              "(same code path; difference is noise)")
    if multi_on:
        print(f"  Decomposed questions   ({len(multi_on)}): "
              f"{mean([r['ms'] for r in multi_off]):.0f} ms off -> "
              f"{mean([r['ms'] for r in multi_on]):.0f} ms on "
              f"({mean([r['n_sub_questions'] for r in multi_on]):.1f} retrieval passes each)")

    # ---- detector vs the hand labels --------------------------------------
    print()
    print(rule())
    print("  DETECTOR vs THE HAND-ASSIGNED intent_group LABELS")
    print(rule("-"))
    disagreements = [
        r for r in on["rows"]
        if r["intent_group"] in ("control_single", "bundled_multi")
        and r["decomposed"] != (r["intent_group"] == "bundled_multi")
    ]
    labelled = [r for r in on["rows"] if r["intent_group"] in ("control_single", "bundled_multi")]
    print(f"  Agreement: {len(labelled) - len(disagreements)}/{len(labelled)}")
    for row in disagreements:
        print(f"    {row['id']}: labelled {row['intent_group']}, "
              f"detected {'multi' if row['decomposed'] else 'single'}")
        print(f"      {row['question']}")
    print("  A disagreement is not automatically a detector error - see the")
    print("  write-up in evaluation/results/DECOMPOSITION.md.")

    # ---- refusals ----------------------------------------------------------
    refuse_off = run_refusals(pipeline, unanswerable, enabled=False)
    refuse_on = run_refusals(pipeline, unanswerable, enabled=True)
    print()
    print(rule())
    print(f"  UNANSWERABLE QUESTIONS - refused in code by the relevance gate (n={len(unanswerable)})")
    print(rule("-"))
    print(f"  {'ID':<6} {'OFF':<8} {'ON':<8} {'SPLIT':<6} QUESTION")
    for a, b in zip(refuse_off, refuse_on):
        print(f"  {a['id']:<6} {'refused' if a['gate_refused'] else '-':<8} "
              f"{'refused' if b['gate_refused'] else '-':<8} "
              f"{'yes' if b['decomposed'] else 'no':<6} {a['question'][:62]}")
    n_off = sum(r["gate_refused"] for r in refuse_off)
    n_on = sum(r["gate_refused"] for r in refuse_on)
    print(f"  Gate refusals: {n_off}/{len(unanswerable)} off -> {n_on}/{len(unanswerable)} on")

    # ---- rephrasing stress test -------------------------------------------
    stress_off = run_stress(pipeline, enabled=False)
    stress_on = run_stress(pipeline, enabled=True)
    print()
    print(rule())
    print("  REPHRASING STRESS TEST (step 4) - is the target drug label in the prompt?")
    print(rule("-"))
    print(f"  {'DOCUMENT':<14} {'WORDING':<17} {'OFF':>12} {'ON':>12}  SPLIT  QUESTION")
    for a, b in zip(stress_off, stress_on):
        def cell(r: dict) -> str:
            score = f"{r['target_best_score']:+.2f}" if r["target_best_score"] is not None else "  -  "
            return f"{'IN' if r['in_prompt'] else 'OUT'} {score}"
        print(f"  {a['document'][:14]:<14} {a['kind']:<17} {cell(a):>12} {cell(b):>12}  "
              f"{'yes' if b['decomposed'] else 'no ':<5}  {a['question'][:48]}")
    print("  Score = best rerank score of the target document among chunks that")
    print("  reached tier selection; '-' means none of its chunks got that far.")
    print(rule())

    if args.save:
        save_json(
            {
                "config": {
                    "max_sub_questions": CONFIG.decomposition_max_sub_questions,
                    "anchor_max_words": CONFIG.decomposition_anchor_max_words,
                    "min_standalone_words": CONFIG.decomposition_min_standalone_words,
                    "llm_fallback": CONFIG.decomposition_llm_fallback,
                    "max_context_blocks": CONFIG.max_context_blocks,
                },
                "summary": {
                    group or "all": {
                        "off": list(rate(off["rows"], group)),
                        "on": list(rate(on["rows"], group)),
                    }
                    for group in ("control_single", "bundled_multi", None)
                },
                "fixed": fixed,
                "regressed": broken,
                "still_failing": still_failing,
                "off": off["rows"],
                "on": on["rows"],
                "refusals": {"off": refuse_off, "on": refuse_on},
                "stress_test": {"off": stress_off, "on": stress_on},
            },
            Path(args.save),
        )
        print(f"  Saved: {args.save}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
