"""
Part 5: re-measure the relevance gate and the top-k values on the scaled corpus.

    python scripts/gate_recalibration.py
    python scripts/gate_recalibration.py --no-topk        # gate sweep only
    python scripts/gate_recalibration.py --json out.json

WHY NOTHING IS ASSUMED TO TRANSFER
----------------------------------
POOL_FLOOR (-3.0), TIER_RELEVANCE_THRESHOLD (-3.0) and RELATIVE_MARGIN (9.0)
were fitted on a few hundred chunks. Cross-encoder logits have no absolute
meaning, and the one thing that reliably moves them is how much the pool has
to compete: at 4,000 documents an answerable question's best chunk should
score HIGHER (there is more, and better, material) while an unanswerable
question's best chunk should ALSO score higher (170x more chances for
something to look superficially relevant). Those two move the same way, so
whether the gate still separates them is an empirical question, not a
deduction.

WHAT IS REPORTED, AND THE DISTINCTION THAT MATTERS MOST
-------------------------------------------------------
REFUSAL IS TWO DIFFERENT NUMBERS and the README's old figures conflated them:

  GATE-ONLY refusal - the code refuses before any model call, because the
  pool's top reranked score is below POOL_FLOOR. Deterministic, measurable
  without an LLM, and what this script measures.

  END-TO-END refusal - the answer contains the exact
  INSUFFICIENT_CONTEXT_MESSAGE, whether because the gate fired OR because the
  grounding prompt made the model say it. Needs a model call, is not
  deterministic, and is measured in Part 7 on the generation subset.

They are reported separately everywhere. A gate-only refusal rate presented as
an end-to-end one overstates what the deterministic layer does; the reverse
understates it.

The third number is the cost: the FALSE-BLOCK RATE, the share of ANSWERABLE
questions the gate would refuse. Every threshold change is reported against
both sets, because the gate history (evaluation/results/
relevance_gate_history.md) records exactly one lesson: every previous change
traded one for the other, and a change reported on one set alone looked free.

CHANGE ONLY ON EVIDENCE. This script does not edit config.py. It prints the
curve and names the value the curve supports; a change is then made by hand,
with the measurement quoted next to it.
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
from src.evaluation import format_interval, wilson_interval
from src.hybrid_retrieval import HybridRetriever
from src.logging_config import get_logger, setup_logging
from src.measure import percentile

configure_stdout()
LOG_PATH = setup_logging()
logger = get_logger(__name__)

EVAL_SET = CONFIG.project_root / "evaluation" / "scale_eval_set.json"
ONCOLOGY_EVAL_SET = CONFIG.project_root / "evaluation" / "oncology_eval_set.json"

# Thresholds swept for the pool floor. The current value is -3.0; the sweep
# spans the band the gate history shows is live (-8 to 0) at 0.5 resolution.
POOL_FLOOR_SWEEP = [round(-8.0 + 0.5 * i, 1) for i in range(17)]


def load_answerable() -> list[dict]:
    """Questions known to be answerable, from the hand-written sets plus (b)."""
    questions: list[dict] = []
    for question, stem, tier in ONCOLOGY_TEST_SET:
        questions.append({
            "question": question, "source": "coverage_sweep",
            "expected_documents": [f"{tier}/{stem}"], "hand_written": True,
        })
    if ONCOLOGY_EVAL_SET.exists():
        payload = json.loads(ONCOLOGY_EVAL_SET.read_text(encoding="utf-8"))
        for entry in payload.get("multi_factor", []):
            questions.append({
                "question": entry["question"], "source": "multi_factor_prescale",
                "expected_documents": [], "hand_written": True,
            })
    if EVAL_SET.exists():
        payload = json.loads(EVAL_SET.read_text(encoding="utf-8"))
        sets = payload.get("sets", {})
        for entry in sets.get("chunk_grounded", {}).get("questions", []):
            questions.append({
                "question": entry["question"], "source": "chunk_grounded_synthetic",
                "expected_documents": [entry["document_id"]],
                "hand_written": False,
                "tier": entry.get("tier"), "cancer_type": entry.get("cancer_type"),
            })
        for entry in sets.get("multi_factor", {}).get("questions", []):
            questions.append({
                "question": entry["question"], "source": "multi_factor_scale",
                "expected_documents": entry.get("required_documents", []),
                "hand_written": True,
            })
    return questions


def load_unanswerable() -> list[dict]:
    """Only questions whose subject is VERIFIED ABSENT from this corpus.

    THE PRE-SCALE OUT-OF-CORPUS SET IS DELIBERATELY EXCLUDED, and that is a
    finding rather than a convenience. All eight of its questions - stage II
    cholangiocarcinoma, CLL, small cell lung cancer, rectal cancer, Merkel cell
    carcinoma, pleural mesothelioma, Ewing sarcoma, IDH-mutant glioblastoma -
    name subjects the 4,000-document corpus now COVERS, which
    scripts/scale_regression.py verifies by searching the indexed text.

    Leaving them in would put eight answerable questions into the
    "unanswerable" distribution. That would raise the best unanswerable score,
    make the two distributions look less separable than they are, and credit
    the gate with refusals it should not be making - each one would be a
    refusal of a question the corpus can answer. The whole point of Part 5 is
    to decide a threshold from the gap between these two distributions, so
    contaminating one of them is the one thing that cannot be allowed.

    Part 6's set (c) replaces it: subjects whose absence is verified against
    the indexed text, including near-misses inside oncology.
    """
    questions: list[dict] = []
    if EVAL_SET.exists():
        payload = json.loads(EVAL_SET.read_text(encoding="utf-8"))
        for entry in payload.get("sets", {}).get("unanswerable", {}).get("questions", []):
            if not entry.get("absence_verified", False):
                continue
            questions.append({
                "question": entry["question"], "why": entry.get("distance", ""),
                "source": "unanswerable_scale", "distance": entry.get("distance"),
            })
    return questions


def top_scores(retriever: HybridRetriever, questions: list[dict],
               label: str) -> list[dict]:
    """Reranked pool top score for every question."""
    rows: list[dict] = []
    for index, entry in enumerate(questions, start=1):
        reranked = retriever.retrieve_hybrid(
            entry["question"], CONFIG.rerank_candidates, use_reranker=True
        )
        top = float(reranked[0].score) if reranked else float("-inf")
        expected = set(entry.get("expected_documents") or [])
        found_rank = None
        for position, item in enumerate(reranked, start=1):
            if item.chunk.document_id in expected:
                found_rank = position
                break
        rows.append({
            **{k: v for k, v in entry.items() if k != "expected_documents"},
            "expected_documents": sorted(expected),
            "top_score": round(top, 3),
            "top_document": reranked[0].chunk.document_id if reranked else None,
            "top_tier": reranked[0].chunk.source_tier if reranked else None,
            "expected_rank": found_rank,
            "pool_size": len(reranked),
            "scores": [round(float(i.score), 3) for i in reranked[:5]],
        })
        if index % 25 == 0 or index == len(questions):
            print(f"    {label}: {index}/{len(questions)}")
    return rows


def distribution(rows: list[dict]) -> dict:
    scores = [r["top_score"] for r in rows if r["top_score"] != float("-inf")]
    if not scores:
        return {}
    return {
        "n": len(scores),
        "min": round(min(scores), 3),
        "p05": round(percentile(scores, 0.05), 3),
        "p25": round(percentile(scores, 0.25), 3),
        "median": round(percentile(scores, 0.50), 3),
        "p75": round(percentile(scores, 0.75), 3),
        "p95": round(percentile(scores, 0.95), 3),
        "max": round(max(scores), 3),
        "mean": round(sum(scores) / len(scores), 3),
    }


def sweep(answerable: list[dict], unanswerable: list[dict]) -> list[dict]:
    """Blocked-answerable vs caught-unanswerable at each candidate floor."""
    rows = []
    for floor in POOL_FLOOR_SWEEP:
        blocked = [r for r in answerable if r["top_score"] < floor]
        caught = [r for r in unanswerable if r["top_score"] < floor]
        low_b, high_b = wilson_interval(len(blocked), len(answerable))
        low_c, high_c = wilson_interval(len(caught), len(unanswerable))
        rows.append({
            "pool_floor": floor,
            "answerable_blocked": len(blocked),
            "answerable_total": len(answerable),
            "false_block_rate": round(
                100 * len(blocked) / len(answerable), 2) if answerable else 0.0,
            "false_block_ci": [round(100 * low_b, 2), round(100 * high_b, 2)],
            "unanswerable_caught": len(caught),
            "unanswerable_total": len(unanswerable),
            "gate_only_refusal_rate": round(
                100 * len(caught) / len(unanswerable), 2) if unanswerable else 0.0,
            "gate_only_refusal_ci": [round(100 * low_c, 2), round(100 * high_c, 2)],
            "blocked_questions": [r["question"][:90] for r in blocked][:6],
        })
    return rows


def topk_recall(retriever: HybridRetriever, questions: list[dict],
                multiplier: int) -> dict:
    """Pool recall at the current k values and at multiplier x them.

    POOL recall, not final recall: the question is whether the right chunk is
    even a CANDIDATE after fusion and reranking. If it is not in the pool, no
    gate setting and no reranker weighting can recover it.
    """
    vector_k = CONFIG.vector_top_k * multiplier
    bm25_k = CONFIG.bm25_top_k * multiplier
    candidates = CONFIG.rerank_candidates * multiplier

    found = 0
    found_in_final = 0
    ranks: list[int] = []
    graded = [q for q in questions if q.get("expected_documents")]
    for index, entry in enumerate(graded, start=1):
        expected = set(entry["expected_documents"])
        reranked = retriever.retrieve_hybrid(
            entry["question"], candidates, use_reranker=True,
            vector_top_k=vector_k, bm25_top_k=bm25_k,
            rerank_candidates=candidates,
        )
        rank = None
        for position, item in enumerate(reranked, start=1):
            if item.chunk.document_id in expected:
                rank = position
                break
        if rank is not None:
            found += 1
            ranks.append(rank)
            if rank <= CONFIG.final_top_k:
                found_in_final += 1
        if index % 50 == 0 or index == len(graded):
            print(f"    top-k x{multiplier}: {index}/{len(graded)}")

    low, high = wilson_interval(found, len(graded))
    low_f, high_f = wilson_interval(found_in_final, len(graded))
    return {
        "multiplier": multiplier,
        "vector_top_k": vector_k,
        "bm25_top_k": bm25_k,
        "rerank_candidates": candidates,
        "n": len(graded),
        "pool_recall": round(found / len(graded), 4) if graded else 0.0,
        "pool_recall_ci": [round(low, 4), round(high, 4)],
        "final_top_k_recall": round(found_in_final / len(graded), 4) if graded else 0.0,
        "final_top_k_recall_ci": [round(low_f, 4), round(high_f, 4)],
        "median_rank_when_found": round(percentile([float(r) for r in ranks], 0.5), 1)
                                  if ranks else None,
        "p95_rank_when_found": round(percentile([float(r) for r in ranks], 0.95), 1)
                               if ranks else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Re-calibrate the gate at scale")
    parser.add_argument("--json", default="evaluation/results/gate_recalibration.json")
    parser.add_argument("--no-topk", action="store_true")
    parser.add_argument("--limit-answerable", type=int, default=0,
                        help="cap the answerable set (0 = all)")
    args = parser.parse_args()

    answerable_questions = load_answerable()
    if args.limit_answerable:
        answerable_questions = answerable_questions[:args.limit_answerable]
    unanswerable_questions = load_unanswerable()

    print("=" * 110)
    print("  DomainRAG - Part 5 gate re-calibration at scale")
    print("=" * 110)
    retriever = HybridRetriever.load(CONFIG)
    print(f"  Chunks in index     : {retriever.chunk_count:,}")
    print(f"  Answerable questions: {len(answerable_questions)} "
          f"({sum(1 for q in answerable_questions if q['hand_written'])} hand-written, "
          f"{sum(1 for q in answerable_questions if not q['hand_written'])} synthetic)")
    print(f"  Unanswerable        : {len(unanswerable_questions)} "
          f"(verified-absent only; the 8 pre-scale out-of-corpus questions are "
          f"EXCLUDED - the corpus now covers all of them, see "
          f"scale_regression.json)")
    print(f"  Current POOL_FLOOR  : {CONFIG.pool_floor}   "
          f"TIER_RELEVANCE_THRESHOLD: {CONFIG.tier_relevance_threshold}   "
          f"RELATIVE_MARGIN: {CONFIG.relative_margin}")
    print(f"  Per-call k          : vector {CONFIG.vector_top_k}, "
          f"bm25 {CONFIG.bm25_top_k}, rerank candidates {CONFIG.rerank_candidates}, "
          f"final {CONFIG.final_top_k}")
    print("=" * 110)
    print()

    print("  Scoring answerable questions ...")
    answerable = top_scores(retriever, answerable_questions, "answerable")
    print("  Scoring unanswerable questions ...")
    unanswerable = top_scores(retriever, unanswerable_questions, "unanswerable")

    hand_written = [r for r in answerable if r.get("hand_written")]
    synthetic = [r for r in answerable if not r.get("hand_written")]

    print()
    print("  TOP-SCORE DISTRIBUTIONS (reranked pool top, cross-encoder logits)")
    print()
    print(f"  {'SET':<34} {'N':>5} {'MIN':>8} {'P05':>8} {'MED':>8} {'P95':>8} {'MAX':>8}")
    print(f"  {'-' * 34} {'-' * 5} {'-' * 8} {'-' * 8} {'-' * 8} {'-' * 8} {'-' * 8}")
    sets = [
        ("answerable (all)", answerable),
        ("answerable (hand-written)", hand_written),
        ("answerable (synthetic, set b)", synthetic),
        ("unanswerable (all)", unanswerable),
    ]
    for distance in ("other_domain", "other_specialty", "near_miss"):
        subset = [r for r in unanswerable if r.get("distance") == distance]
        if subset:
            sets.append((f"unanswerable - {distance}", subset))
    distributions = {}
    for label, rows in sets:
        stats = distribution(rows)
        distributions[label] = stats
        if stats:
            print(f"  {label:<34} {stats['n']:>5} {stats['min']:>8.2f} "
                  f"{stats['p05']:>8.2f} {stats['median']:>8.2f} "
                  f"{stats['p95']:>8.2f} {stats['max']:>8.2f}")

    overlap_low = distribution(answerable).get("min")
    overlap_high = distribution(unanswerable).get("max")
    print()
    print(f"  Worst answerable top score : {overlap_low}")
    print(f"  Best unanswerable top score: {overlap_high}")
    separable = (overlap_low is not None and overlap_high is not None
                 and overlap_low > overlap_high)
    print(f"  Separable by a single absolute threshold? "
          f"{'YES' if separable else 'NO - the two sets overlap'}")

    print()
    print("  POOL_FLOOR SWEEP")
    print()
    print(f"  {'FLOOR':>7} {'ANSWERABLE BLOCKED':>20} {'FALSE-BLOCK %':>14} "
          f"{'95% CI':>18} {'UNANSW CAUGHT':>14} {'GATE-ONLY REFUSAL %':>20} {'95% CI':>18}")
    print(f"  {'-' * 7} {'-' * 20} {'-' * 14} {'-' * 18} {'-' * 14} {'-' * 20} {'-' * 18}")
    sweep_rows = sweep(answerable, unanswerable)
    for row in sweep_rows:
        marker = "  <- current" if row["pool_floor"] == CONFIG.pool_floor else ""
        blocked = f"{row['answerable_blocked']}/{row['answerable_total']}"
        caught = f"{row['unanswerable_caught']}/{row['unanswerable_total']}"
        block_ci = format_interval(
            row["false_block_ci"][0] / 100, row["false_block_ci"][1] / 100, 3
        )
        refusal_ci = format_interval(
            row["gate_only_refusal_ci"][0] / 100, row["gate_only_refusal_ci"][1] / 100, 3
        )
        print(f"  {row['pool_floor']:>7.1f} {blocked:>20} "
              f"{row['false_block_rate']:>13.1f}% {block_ci:>18} {caught:>14} "
              f"{row['gate_only_refusal_rate']:>19.1f}% {refusal_ci:>18}{marker}")

    current = next(r for r in sweep_rows if r["pool_floor"] == CONFIG.pool_floor)
    print()
    print(f"  AT THE CURRENT FLOOR ({CONFIG.pool_floor}):")
    print(f"    false-block rate (answerable refused) : "
          f"{current['answerable_blocked']}/{current['answerable_total']} = "
          f"{current['false_block_rate']:.1f}%")
    print(f"    gate-only refusal rate (unanswerable) : "
          f"{current['unanswerable_caught']}/{current['unanswerable_total']} = "
          f"{current['gate_only_refusal_rate']:.1f}%")
    if current["blocked_questions"]:
        print("    answerable questions it would refuse:")
        for question in current["blocked_questions"]:
            print(f"      - {question}")

    topk = []
    if not args.no_topk:
        print()
        print("  TOP-K / RERANK-CANDIDATE RECALL (pool recall, retrieval only)")
        print()
        for multiplier in (1, 2):
            topk.append(topk_recall(retriever, answerable_questions, multiplier))
        print()
        print(f"  {'SETTING':<46} {'N':>5} {'POOL RECALL':>12} {'95% CI':>18} "
              f"{'IN final_top_k':>15} {'MED RANK':>9}")
        print(f"  {'-' * 46} {'-' * 5} {'-' * 12} {'-' * 18} {'-' * 15} {'-' * 9}")
        for row in topk:
            label = (f"x{row['multiplier']}: vec {row['vector_top_k']}, "
                     f"bm25 {row['bm25_top_k']}, cand {row['rerank_candidates']}")
            print(f"  {label:<46} {row['n']:>5} {row['pool_recall']:>12.3f} "
                  f"{format_interval(*row['pool_recall_ci']):>18} "
                  f"{row['final_top_k_recall']:>15.3f} "
                  f"{(row['median_rank_when_found'] or 0):>9.1f}")

    print()
    print("=" * 110)
    print("  WHAT THE MEASUREMENT SUPPORTS")
    print("=" * 110)
    recommendations: list[str] = []
    if current["false_block_rate"] > 2.0:
        candidates = [r for r in sweep_rows if r["false_block_rate"] <= 1.0]
        best = max(candidates, key=lambda r: r["gate_only_refusal_rate"]) if candidates else None
        recommendations.append(
            f"POOL_FLOOR {CONFIG.pool_floor} now refuses "
            f"{current['false_block_rate']:.1f}% of ANSWERABLE questions. "
            + (f"The highest floor keeping false blocks under 1% is "
               f"{best['pool_floor']}, which catches "
               f"{best['gate_only_refusal_rate']:.1f}% of unanswerable ones."
               if best else "No swept floor keeps false blocks under 1%.")
        )
    else:
        recommendations.append(
            f"POOL_FLOOR {CONFIG.pool_floor} blocks "
            f"{current['false_block_rate']:.1f}% of answerable questions - no "
            f"evidence of a false-block problem, so NO CHANGE is justified on "
            f"that side."
        )
    # A STRICTLY BETTER OPERATING POINT IS ALWAYS CHECKED FOR, not only when
    # the current one looks bad.
    #
    # The first version of this logic only looked for a better floor when
    # gate-only refusal was already under 40%. On this corpus it was 57.9%, so
    # the check was skipped - and it would have found four floors that catch
    # MORE unanswerable questions with NO additional measured false blocks.
    # "The current setting is not failing" is not the same as "no better
    # setting exists", and only the second justifies leaving it alone.
    strictly_better = [
        r for r in sweep_rows
        if r["false_block_rate"] <= current["false_block_rate"]
        and r["gate_only_refusal_rate"] > current["gate_only_refusal_rate"]
    ]
    if strictly_better:
        worst_answerable = distribution(answerable).get("min")
        # MARGIN IS THE DECIDING CRITERION, not the catch rate.
        #
        # evaluation/results/relevance_gate_history.md records that a 0.36
        # logit shift from a formatting change once flipped a question across
        # the gate. A floor whose distance to the worst answerable question is
        # smaller than that is inside the noise of the system it is gating,
        # however good it looks on one sample. So the recommendation is the
        # highest floor keeping a margin of at least 4x that sensitivity.
        sensitivity = 0.36
        safe_margin = 4 * sensitivity
        safe = [
            r for r in strictly_better
            if worst_answerable is not None
            and (worst_answerable - r["pool_floor"]) >= safe_margin
        ]
        best = max(safe, key=lambda r: r["gate_only_refusal_rate"]) if safe else None
        aggressive = max(strictly_better, key=lambda r: r["gate_only_refusal_rate"])

        if best is not None:
            recommendations.append(
                f"A STRICTLY BETTER FLOOR EXISTS. POOL_FLOOR "
                f"{current['pool_floor']} catches "
                f"{current['gate_only_refusal_rate']:.1f}% "
                f"({current['unanswerable_caught']}/{current['unanswerable_total']}) "
                f"with {current['false_block_rate']:.1f}% false blocks. "
                f"POOL_FLOOR {best['pool_floor']} catches "
                f"{best['gate_only_refusal_rate']:.1f}% "
                f"({best['unanswerable_caught']}/{best['unanswerable_total']}) "
                f"with the same {best['false_block_rate']:.1f}% false blocks "
                f"({best['answerable_blocked']}/{best['answerable_total']}), and "
                f"keeps {worst_answerable - best['pool_floor']:.2f} logits of "
                f"margin to the worst answerable question ({worst_answerable}) - "
                f"more than 4x the 0.36-logit sensitivity the gate history "
                f"records. RECOMMENDED."
            )
        if aggressive is not best and worst_answerable is not None:
            recommendations.append(
                f"NOT recommended despite looking better: POOL_FLOOR "
                f"{aggressive['pool_floor']} catches "
                f"{aggressive['gate_only_refusal_rate']:.1f}% at "
                f"{aggressive['false_block_rate']:.1f}% measured false blocks, "
                f"but leaves only "
                f"{worst_answerable - aggressive['pool_floor']:.2f} logits to the "
                f"worst answerable question - at or below the 0.36-logit shift "
                f"that a formatting change has already been observed to cause. "
                f"That is inside the noise of the system being gated."
            )
    else:
        recommendations.append(
            f"Gate-only refusal is {current['gate_only_refusal_rate']:.1f}% "
            f"and NO higher floor improves it without blocking more answerable "
            f"questions. The grounding prompt remains the primary defence, as "
            f"it was pre-scale."
        )

    # Did the calibration transfer? This is the question Part 5 exists to ask,
    # and the answer is a comparison of the floor's POSITION relative to the
    # distribution, not of the floor's value.
    worst_now = distribution(answerable).get("min")
    if worst_now is not None:
        offset = worst_now - current["pool_floor"]
        recommendations.append(
            f"CALIBRATION TRANSFER: the floor sits {offset:+.2f} logits from "
            f"the worst answerable question ({worst_now}). Pre-scale it sat "
            f"-0.58 from it (worst answerable -3.579 against a -3.0 floor), "
            f"which is why it blocked 1 of 59 answerable questions then and "
            f"blocks 0 of {current['answerable_total']} now. The scores moved "
            f"up with the corpus; the threshold did not, so the SAME NUMBER "
            f"now implements a materially more permissive policy than the one "
            f"it was chosen to implement."
        )
    if topk and len(topk) == 2:
        gain = topk[1]["pool_recall"] - topk[0]["pool_recall"]
        low1, high1 = topk[0]["pool_recall_ci"]
        low2, high2 = topk[1]["pool_recall_ci"]
        overlapping = not (high1 < low2 or high2 < low1)
        recommendations.append(
            f"Doubling the k values changes pool recall by {gain:+.3f} "
            f"({topk[0]['pool_recall']:.3f} -> {topk[1]['pool_recall']:.3f}); "
            + ("the confidence intervals OVERLAP, so this sample cannot "
               "distinguish them and the cheaper setting stands."
               if overlapping else
               "the confidence intervals do NOT overlap, so the difference is "
               "real at this sample size.")
        )
    for line in recommendations:
        print(f"  * {line}")
    print()
    print("  This script does not edit config.py. A change goes in by hand with "
          "the number above quoted next to it.")
    print("=" * 110)

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "chunks_in_index": retriever.chunk_count,
        "config_at_measurement": {
            "pool_floor": CONFIG.pool_floor,
            "tier_relevance_threshold": CONFIG.tier_relevance_threshold,
            "relative_margin": CONFIG.relative_margin,
            "absolute_floor": CONFIG.absolute_floor,
            "vector_top_k": CONFIG.vector_top_k,
            "bm25_top_k": CONFIG.bm25_top_k,
            "rerank_candidates": CONFIG.rerank_candidates,
            "final_top_k": CONFIG.final_top_k,
        },
        "distributions": distributions,
        "separable_by_absolute_threshold": separable,
        "worst_answerable_top_score": overlap_low,
        "best_unanswerable_top_score": overlap_high,
        "pool_floor_sweep": sweep_rows,
        "at_current_floor": current,
        "topk_comparison": topk,
        "recommendations": recommendations,
        "answerable_rows": answerable,
        "unanswerable_rows": unanswerable,
        "excluded_from_unanswerable": {
            "set": "the 8 pre-scale out_of_corpus questions",
            "reason": "all 8 name subjects the scaled corpus now covers, "
                      "verified by searching the indexed text in "
                      "scale_regression.json. Including them would put "
                      "answerable questions into the unanswerable "
                      "distribution and make the two sets look less "
                      "separable than they are.",
        },
        "definitions": {
            "gate_only_refusal": "code refuses before any model call because "
                                 "the reranked pool's top score < POOL_FLOOR",
            "end_to_end_refusal": "the generated answer contains the exact "
                                  "insufficient-context message, whether from "
                                  "the gate or from the grounding prompt - "
                                  "measured in Part 7, not here",
            "false_block": "an ANSWERABLE question the gate would refuse",
        },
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
