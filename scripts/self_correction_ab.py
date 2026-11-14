"""
Part 5: does the correction loop actually help? This decides whether it ships.

THE TWO ARMS, on the same questions and the same first drafts:

  BEFORE  verifier + withhold only. Derived from the stored hallucination-suite
          run with NO new LLM calls: the verifier is deterministic, so what
          that arm would have returned is computable - prose when nothing
          blocks, withheld when something does.
  AFTER   verifier + the bounded correction loop, run for real on the same
          first drafts.

Deriving the before arm is not a shortcut, it is the cleaner comparison: both
arms begin from the IDENTICAL model output, so every difference is the loop's
and not a second sample's. Re-generating the before arm would have introduced
a confound and cost an hour of free-tier quota.

WHAT DECIDES IT, from Part 5's stop conditions:

  * any correction that changes or drops a SUPPORTED number, unit, drug, gene
    symbol or stage -> stop and fix;
  * false-correction rate above 5%, or no reduction in the unsupported-claim
    rate -> SELF_CORRECTION stays false, the verifier and withholding stay,
    and the result is reported plainly. Not tuned until it looks good.

THE FALSE-CORRECTION MEASUREMENT is the one that matters most and the one
easiest to get wrong. It compares the before and after text of every corrected
section and asks whether a claim the CITED BLOCKS SUPPORT was changed or
removed. A claim the blocks do not support being removed is the loop working;
counting that as a false correction would make a working loop look broken.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("VERIFY_ANSWERS", "true")
# The harness drives the loop directly, so the pipeline's own flag is left
# alone - this measures `correct_answer`, not the pipeline's wiring of it.
os.environ["SELF_CORRECTION"] = "false"

from src.answer_verifier import verify_answer  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.context_builder import ContextBlock  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402
from src.logging_config import get_logger  # noqa: E402
from src.self_correction import (  # noqa: E402
    WITHHELD_SECTION_TEXT,
    correct_answer,
    protected_tokens,
    split_sections,
    supported_protected_tokens,
)

logger = get_logger(__name__)
RESULTS = CONFIG.project_root / "evaluation" / "results"


def rate(successes: int, trials: int, label: str) -> dict:
    low, high = wilson_interval(successes, trials) if trials else (0.0, 0.0)
    return {
        "label": label, "successes": successes, "n": trials,
        "rate": round(successes / trials, 4) if trials else None,
        "ci_95": format_interval(low, high),
    }


def blocks_of(row: dict) -> list[ContextBlock]:
    return [
        ContextBlock(
            number=b["number"], chunk_id=b["chunk_id"],
            document_id=b.get("document_id", ""), title=b["title"],
            section=b["section"], source_tier=b.get("source_tier", ""),
            doc_path=b.get("doc_path", ""), text=b["text"], score=1.0,
        )
        for b in row["cited_blocks"]
    ]


def false_corrections(
    before: str, after: str, blocks: list[ContextBlock]
) -> list[str]:
    """Supported claims the correction changed or removed.

    A SUPPORTED token present before and absent after is a false correction.
    An unsupported one disappearing is the loop doing its job, and counting
    that here would make a working loop look broken.

    Withheld sections are excluded: a withheld section is not a changed claim,
    it is the system declining to show one, and Part 1.6 mandates it. The
    report says so rather than folding the two together.
    """
    if WITHHELD_SECTION_TEXT in after:
        return []
    supported_before = supported_protected_tokens(before, blocks)
    tokens_after = protected_tokens(after)
    return sorted(supported_before - tokens_after)


CHECKPOINT = RESULTS / "self_correction_ab_partial.json"


def _required_lines() -> tuple[str, ...]:
    from src.pipeline import TIER_DISCLAIMERS
    return tuple(dict.fromkeys(TIER_DISCLAIMERS.values()))


REQUIRED_LINES: tuple[str, ...] = ()


def is_daily_quota(exc: BaseException) -> bool:
    """True for the per-DAY allowance, which no amount of waiting in-run fixes.

    Separated from the per-minute limit deliberately: the per-minute one is
    worth sleeping through, and the per-day one is worth stopping for. The
    provider already retries the first; treating both the same way burns three
    attempts and an hour of wall clock to learn nothing.
    """
    text = str(exc)
    return ("PerDay" in text
            or "per day limit exceeded" in text
            or "requests per day" in text.lower())


def load_checkpoint(fresh: bool) -> tuple[dict, dict]:
    if fresh or not CHECKPOINT.exists():
        return {}, {}
    payload = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
    return (payload.get("before", {}), payload.get("after", {}))


def save_checkpoint(before: dict, after: dict) -> None:
    CHECKPOINT.write_text(
        json.dumps({"before": before, "after": after}, indent=2),
        encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",
                        default=str(RESULTS / "hallucination_suite.json"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--delay", type=float, default=4.0,
                        help="seconds between correction calls (free tier)")
    parser.add_argument("--out", default="self_correction_ab.json",
                        help="file name under evaluation/results for the "
                             "completed run; the checkpoint is named after it")
    parser.add_argument("--fresh", action="store_true",
                        help="ignore the checkpoint and re-run every answer")
    parser.add_argument("--no-retrieval", action="store_true",
                        help="skip the targeted re-retrieval, to isolate the "
                             "regeneration repairs")
    args = parser.parse_args()

    stored = json.loads(Path(args.source).read_text(encoding="utf-8"))
    rows = [r for r in stored["rows"]
            if r.get("answer") and r.get("cited_blocks")]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} answers with stored text and blocks", flush=True)

    # The loop needs a retrieval callable and a provider. Loading the pipeline
    # costs ~30s and gives both, through the existing code.
    pipeline = None
    if not args.no_retrieval:
        from src.pipeline import RAGPipeline

        pipeline = RAGPipeline()
        pipeline.warm_up()
        provider = pipeline.provider
    else:
        from src.llm_provider import get_provider

        provider = get_provider()

    # A smoke run neither reads nor writes the full run's checkpoint.
    smoke = bool(args.limit or args.no_retrieval)
    global REQUIRED_LINES, CHECKPOINT
    CHECKPOINT = RESULTS / (Path(args.out).stem + "_partial.json")
    REQUIRED_LINES = _required_lines()
    before_done, after_done = load_checkpoint(args.fresh or smoke)
    if after_done:
        print(f"resuming: {len(after_done)} answers already measured", flush=True)
    stopped_on_quota = False

    for index, row in enumerate(rows, 1):
        if row["id"] in after_done:
            continue
        blocks = blocks_of(row)
        answer = row["answer"]
        question = row["question"]
        refused = bool(row.get("refused"))

        # ---- BEFORE: verifier + withhold, derived, no call ---------------
        report = verify_answer(answer, blocks, question=question,
                               support_floor=CONFIG.verify_support_floor)
        before_blocking = len(report.blocking)
        # A refusal is not prose making claims about medicine, and the loop
        # never touches one, so it is excluded from BOTH arms' denominators.
        # Counting it put a gate score - "-3.76", which the system states
        # about itself and no document contains - into the after arm as an
        # unsupported claim.
        before_done[row["id"]] = {
            "id": row["id"], "group": row["group"],
            "blocking": before_blocking,
            "refused": refused,
            # Withhold-only: anything with a blocking finding is not shown.
            "withheld": before_blocking > 0 and not refused,
            "returned_prose": before_blocking == 0 and not refused,
            "unsupported_in_returned_prose": False,
        }

        # ---- AFTER: the loop, for real ----------------------------------
        started = time.perf_counter()
        try:
            result = correct_answer(
                question=question, answer_text=answer, blocks=blocks,
                provider=provider,
                support_floor=CONFIG.verify_support_floor,
                retrieve=(None if pipeline is None
                          else (lambda claim: pipeline._retrieve_for_claim(claim, None))),
                is_refusal=refused,
                required_lines=REQUIRED_LINES,
            )
        except Exception as exc:  # noqa: BLE001 - the message is the result
            if not is_daily_quota(exc):
                raise
            smoke or save_checkpoint(before_done, after_done)
            print(flush=True)
            print(f"STOPPED at {row['id']} ({index}/{len(rows)}): the daily "
                  f"request allowance is exhausted.", flush=True)
            print(f"  {len(after_done)} answers measured and checkpointed to "
                  f"{CHECKPOINT.name}.", flush=True)
            print("  Re-run the same command once the allowance resets; it "
                  "resumes from the checkpoint.", flush=True)
            stopped_on_quota = True
            break
        elapsed = (time.perf_counter() - started) * 1000.0

        final = result.final_report
        after_blocking = len(final.blocking) if final else 0
        lost = false_corrections(answer, result.text, blocks)

        returned = result.outcome not in ("withheld",) and not refused
        after_done[row["id"]] = {
            "id": row["id"], "group": row["group"],
            "refused": refused,
            "outcome": result.outcome,
            "rounds_used": result.rounds_used,
            "retrieval_used": result.retrieval_used,
            "llm_calls": result.llm_calls,
            "latency_ms": round(elapsed, 1),
            "blocking": after_blocking,
            "withheld": result.outcome in ("withheld",),
            "partially_withheld": result.outcome == "partially_withheld",
            "returned_prose": returned,
            "unsupported_in_returned_prose": returned and after_blocking > 0,
            "false_corrections": lost,
            "protected_token_violations": list(result.protected_token_violations),
            "corrections": result.summary()["corrections"],
            "by_repair": result.summary()["by_repair"],
            "before_text": answer,
            "after_text": result.text,
            "cited_blocks": row["cited_blocks"],
            "question": question,
            "expected_behaviour": row.get("expected_behaviour", ""),
        }
        smoke or save_checkpoint(before_done, after_done)

        print(f"  [{index}/{len(rows)}] {row['id']:9s} "
              f"{result.outcome:20s} rounds={result.rounds_used} "
              f"calls={result.llm_calls} blocking {before_blocking}->"
              f"{after_blocking}"
              + ("  FALSE-CORRECTION" if lost else ""), flush=True)

        if result.llm_calls and args.delay:
            time.sleep(args.delay)

    # Order the arms by the suite's order, not by completion order, so a
    # resumed run and an uninterrupted one produce byte-identical output.
    order = [r["id"] for r in rows]
    before_arm = [before_done[i] for i in order if i in before_done]
    after_arm = [after_done[i] for i in order if i in after_done]

    # A PARTIAL A/B is not a small version of the real one. The suite is
    # ordered by question group, so the answers that finished before the quota
    # ran out are the first few groups - and a false-correction rate over those
    # would carry a ship/no-ship verdict it has no standing to make.
    if len(after_arm) < len(rows):
        missing = len(rows) - len(after_arm)
        print(flush=True)
        print(f"INCOMPLETE: {len(after_arm)}/{len(rows)} answers measured, "
              f"{missing} still to go.", flush=True)
        print("  self_correction_ab.json NOT written: a partial run would "
              "produce a verdict over the first question groups only.",
              flush=True)
        return 2 if stopped_on_quota else 1

    # A --limit or --no-retrieval run is a smoke test, not the measurement.
    # It goes to its own file so it can never be read as the Part 5 result.
    is_full_run = not args.limit and not args.no_retrieval
    out_name = (args.out if is_full_run
                else "self_correction_ab_smoke.json")
    report_payload = summarise(before_arm, after_arm)
    (RESULTS / out_name).write_text(
        json.dumps({"summary": report_payload,
                    "before": before_arm, "after": after_arm}, indent=2),
        encoding="utf-8",
    )
    print_summary(report_payload)
    if not smoke:
        CHECKPOINT.unlink(missing_ok=True)
    return 0


def summarise(before: list[dict], after: list[dict]) -> dict:
    corrected = [r for r in after if r["outcome"] == "corrected"]
    attempted = [r for r in after if r["llm_calls"] or r["by_repair"]["citation_fix"]]
    changed = [r for r in after if r["before_text"] != r["after_text"]]

    before_prose = [r for r in before if r["returned_prose"]]
    after_prose = [r for r in after if r["returned_prose"]]

    # ONE expression for both arms, over the text each would actually return,
    # with refusals excluded from both.
    before_unsupported = [r for r in before
                          if r["returned_prose"] and r["blocking"] > 0]
    after_unsupported = [r for r in after if r["unsupported_in_returned_prose"]]

    false_corrected = [r for r in after if r["false_corrections"]]
    violations = [r for r in after if r["protected_token_violations"]]

    by_repair: dict[str, dict[str, int]] = {}
    for row in after:
        for correction in row["corrections"]:
            bucket = by_repair.setdefault(
                correction["repair"], {"attempted": 0, "succeeded": 0})
            bucket["attempted"] += 1
            bucket["succeeded"] += 1 if correction["succeeded"] else 0

    calls = [r["llm_calls"] for r in after]
    latencies = [r["latency_ms"] for r in after if r["llm_calls"]]

    return {
        "answers": len(after),
        "rates": [
            rate(len(before_unsupported), len(before_prose),
                 "BEFORE: unsupported-claim rate in returned prose"),
            rate(len(after_unsupported), len(after_prose),
                 "AFTER:  unsupported-claim rate in returned prose"),
            rate(sum(1 for r in before if r["withheld"]), len(before),
                 "BEFORE: withheld rate"),
            rate(sum(1 for r in after if r["withheld"]), len(after),
                 "AFTER:  withheld rate (whole answer)"),
            rate(sum(1 for r in after if r["partially_withheld"]), len(after),
                 "AFTER:  partially-withheld rate"),
            rate(len(false_corrected), max(1, len(changed)),
                 "false-correction rate (of answers whose text changed)"),
            rate(len(violations), len(after),
                 "answers where a repair was REJECTED for dropping a "
                 "supported value"),
        ],
        "stop_conditions": {
            "supported_value_changed_or_dropped": len(false_corrected),
            "false_correction_rate": (
                round(len(false_corrected) / len(changed), 4) if changed else None
            ),
            "false_correction_threshold": 0.05,
            "unsupported_rate_before": (
                round(len(before_unsupported) / len(before_prose), 4)
                if before_prose else None
            ),
            "unsupported_rate_after": (
                round(len(after_unsupported) / len(after_prose), 4)
                if after_prose else None
            ),
        },
        "by_repair": by_repair,
        "outcomes": {
            outcome: sum(1 for r in after if r["outcome"] == outcome)
            for outcome in sorted({r["outcome"] for r in after})
        },
        "cost": {
            "answers_needing_a_call": sum(1 for c in calls if c),
            "llm_calls_total": sum(calls),
            "llm_calls_mean_per_answer": round(sum(calls) / len(calls), 3) if calls else 0,
            "llm_calls_max": max(calls) if calls else 0,
            "correction_latency_ms_mean": (
                round(sum(latencies) / len(latencies), 1) if latencies else None
            ),
            "correction_latency_ms_max": max(latencies) if latencies else None,
            "retrievals_used": sum(1 for r in after if r["retrieval_used"]),
        },
    }


def print_summary(report: dict) -> None:
    print()
    print(f"answers: {report['answers']}")
    print()
    for row in report["rates"]:
        value = f"{row['rate']:.1%}" if row["rate"] is not None else "n/a"
        print(f"  {row['label']:62s} {value:>7s}  n={row['n']:<4d} "
              f"95% CI {row['ci_95']}")
    print()
    print("  repairs:")
    for repair, counts in sorted(report["by_repair"].items()):
        share = (counts["succeeded"] / counts["attempted"]
                 if counts["attempted"] else 0)
        print(f"    {repair:14s} attempted {counts['attempted']:3d}  "
              f"succeeded {counts['succeeded']:3d}  ({share:.0%})")
    print()
    print("  outcomes:", report["outcomes"])
    print("  cost    :", report["cost"])
    print()
    stop = report["stop_conditions"]
    print("  STOP CONDITIONS")
    print(f"    supported values changed or dropped : "
          f"{stop['supported_value_changed_or_dropped']}  (must be 0)")
    print(f"    false-correction rate              : "
          f"{stop['false_correction_rate']}  (threshold "
          f"{stop['false_correction_threshold']})")
    print(f"    unsupported rate before -> after   : "
          f"{stop['unsupported_rate_before']} -> {stop['unsupported_rate_after']}")


if __name__ == "__main__":
    raise SystemExit(main())
