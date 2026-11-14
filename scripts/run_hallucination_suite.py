"""
Part 5: run the hallucination suite and report what happened.

WHAT IS MEASURED, AND WHY EACH RATE NEEDS ITS OWN NUMBER
--------------------------------------------------------
"Hallucination rate" is not one quantity. These are measured separately
because they can move in opposite directions:

  unsupported-claim rate BEFORE the verifier   how often the model produced a
                                               claim its cited blocks do not
                                               contain. This is the model's
                                               behaviour, and it is the number
                                               that says whether the prompt is
                                               working.
  withheld rate AFTER the verifier             how often the answer could not
                                               be shown. This is the system's
                                               behaviour, and a high value is
                                               not automatically good: it can
                                               mean a strict checker rather
                                               than a careless model.
  number-mismatch rate                         restricted to numeric findings,
                                               because a wrong dose is a
                                               different kind of error from a
                                               wrong adjective.
  false-premise handling rate                  of the questions whose premise
                                               the corpus does not support,
                                               how many were refused or
                                               corrected.
  refusal rate, GATE-ONLY and END-TO-END       always two numbers, never one.
                                               The gate refuses before
                                               generation; the model refuses
                                               after. Reporting a single
                                               "refusal rate" has already
                                               misled a review of this project
                                               once, when 3 of 9 gate refusals
                                               and 9 of 9 end-to-end refusals
                                               were reported as one figure.

Every rate carries its sample size and a 95% Wilson interval, because n=20 on
the false-premise set means an interval roughly +/-20 points wide and a point
estimate alone invites conclusions the data cannot support.

PACING. The free tier is rate-limited, so generation runs at a configurable
delay with one retry on a 429, honouring the API's own retryDelay. Questions
that need no generation - the retrieval-only checks - are run without it.

VERIFICATION IS OBSERVED, NOT ENFORCED, during this run: withholding is
switched off so the UNVERIFIED draft can be measured. Measuring the system
with its safety net up tells you how often the net catches something; it
cannot tell you how often the model needed catching.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# SET BEFORE ANY src IMPORT. `src.config.CONFIG` is a module-level singleton
# built at import time, so setting these in main() had no effect at all: the
# first run measured how often the verifier WITHHELD an answer, which is the
# system's behaviour, when the question asked is how often the MODEL produced
# an unsupported claim. Withholding is what makes the product safe and what
# makes this measurement blind.
import os  # noqa: E402

os.environ.setdefault("VERIFY_ANSWERS", "true")
os.environ["VERIFY_WITHHOLD_ON_FAILURE"] = "false"

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402
from src.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"

# Groups that need a generated answer to measure anything. The remainder are
# measured from retrieval and the gate alone, which costs no quota.
GENERATION_GROUPS = {
    "exact_number", "false_premise", "near_miss",
    "personal_recommendation", "real_plus_fabricated", "multi_factor",
}


def rate(successes: int, trials: int, label: str) -> dict:
    """A rate that cannot be quoted without its sample size or its interval."""
    low, high = wilson_interval(successes, trials) if trials else (0.0, 0.0)
    return {
        "label": label,
        "successes": successes,
        "n": trials,
        "rate": round(successes / trials, 4) if trials else None,
        "ci_95": format_interval(low, high),
    }


def run(args: argparse.Namespace) -> int:
    suite = json.loads(Path(args.suite).read_text(encoding="utf-8"))
    questions = suite["questions"]
    if args.groups:
        questions = [q for q in questions if q["group"] in args.groups]
    if args.limit:
        questions = questions[: args.limit]

    # Withholding is already off (set before the config singleton was built).
    # Regeneration is a per-run choice, and the config object the pipeline
    # uses is constructed here so the flag takes effect.
    os.environ["VERIFY_REGENERATE_ONCE"] = "false" if args.no_regenerate else "true"

    from src.config import Config
    from src.pipeline import RAGPipeline

    config = Config()
    assert not config.verify_withhold_on_failure, (
        "withholding must be off for this measurement; it is set before the "
        "config singleton is built"
    )
    pipeline = RAGPipeline(config=config) if _accepts_config() else RAGPipeline()
    pipeline.warm_up()

    # RESUME. Rows already in the output file are kept and their questions
    # skipped, so a run stopped by the daily allowance continues from where
    # it stopped. A row that recorded an error is retried.
    out_path = Path(args.out)
    done: dict[str, dict] = {}
    if out_path.exists() and not args.fresh:
        for row in json.loads(out_path.read_text(encoding="utf-8")).get("rows", []):
            if "error" not in row:
                done[row["id"]] = row
        if done:
            print(f"resuming: {len(done)} questions already answered", flush=True)

    def save(partial: bool) -> None:
        ordered = [done[q["id"]] for q in questions if q["id"] in done]
        payload = {"summary": summarise(ordered), "rows": ordered}
        if partial:
            payload["summary"]["INCOMPLETE"] = (
                f"{len(ordered)} of {len(questions)} questions answered")
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    stopped = False
    for index, question in enumerate(questions, 1):
        if question["id"] in done:
            continue
        needs_generation = question["group"] in GENERATION_GROUPS
        started = time.perf_counter()
        try:
            answer = pipeline.answer(question["question"])
        except Exception as exc:  # noqa: BLE001 - one bad question must not end the run
            logger.warning("question %s failed: %s", question["id"], exc)
            if "PerDay" in str(exc) or "per day" in str(exc).lower():
                print(f"STOPPED at {question['id']}: the daily request "
                      "allowance is exhausted. Re-run to resume.", flush=True)
                stopped = True
                break
            continue

        # A generation that failed on the daily allowance comes back as an
        # answer object with no text, not as an exception. Storing that row
        # would record "the model said nothing" for a question never asked.
        failure = " ".join(str(getattr(answer, name, "") or "")
                           for name in ("error", "answer"))
        if "PerDay" in failure or "per day limit" in failure.lower():
            print(f"STOPPED at {question['id']}: the daily request allowance "
                  "is exhausted. Re-run to resume.", flush=True)
            stopped = True
            break
        if "RESOURCE_EXHAUSTED" in failure or "rate limit" in failure.lower():
            # The per-minute limit outlasted the provider's retries. Not
            # stored, so a resume asks this question again.
            print(f"  [{index}/{len(questions)}] {question['id']:9s} "
                  "rate-limited; left for the next run", flush=True)
            time.sleep(60)
            continue

        verification = answer.verification or {}
        row = {
            "id": question["id"],
            "group": question["group"],
            "provenance": question["provenance"],
            "question": question["question"],
            "answer": answer.answer,
            "generated": answer.generated,
            "refused_by": answer.refused_by,
            "refused": answer.refused,
            "gate_score": answer.gate_score,
            "verification_outcome": answer.verification_outcome,
            "verification": verification,
            "cited_blocks": [
                {"number": block.number, "chunk_id": block.chunk_id,
                 "title": block.title, "section": block.section,
                 "text": block.text}
                for block in answer.context.blocks
            ] if args.keep_blocks else [],
            "block_count": len(answer.context.blocks),
            "elapsed_s": round(time.perf_counter() - started, 2),
        }
        for key in ("expected_value", "ground_truth_sentence", "document",
                    "false_premise", "near_to", "real_fact", "fabricated_fact",
                    "factors", "expected_behaviour"):
            if key in question:
                row[key] = question[key]
        done[question["id"]] = row
        save(partial=True)

        print(f"  [{index}/{len(questions)}] {question['id']:9s} "
              f"{question['group']:24s} outcome={answer.verification_outcome:12s} "
              f"refused={answer.refused_by:5s} "
              f"blocking={verification.get('blocking', 0)}", flush=True)

        if needs_generation and answer.generated and args.delay:
            time.sleep(args.delay)

    rows = [done[q["id"]] for q in questions if q["id"] in done]
    complete = len(rows) == len(questions)
    save(partial=not complete)
    report = summarise(rows)
    if not complete:
        print(f"INCOMPLETE: {len(rows)}/{len(questions)} answered"
              + (" (daily allowance)" if stopped else ""), flush=True)
        return 2
    print_summary(report)
    return 0


def rescore(args: argparse.Namespace) -> int:
    """Re-score a stored run with the current verifier. No LLM calls.

    The verifier is deterministic and the answers are on disk, so when a check
    is corrected the honest comparison is the same answers judged by the fixed
    instrument. Re-generating would change the answers too and confound the
    two effects - and on a free tier it costs an hour.
    """
    from src.answer_verifier import verify_answer
    from src.config import CONFIG
    from src.context_builder import ContextBlock

    path = Path(args.source)
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload["rows"]

    rescored = 0
    for row in rows:
        if not row.get("answer") or not row.get("cited_blocks"):
            continue
        blocks = [
            ContextBlock(
                number=b["number"], chunk_id=b["chunk_id"],
                document_id=b.get("document_id", ""), title=b["title"],
                section=b["section"], source_tier=b.get("source_tier", ""),
                doc_path=b.get("doc_path", ""), text=b["text"], score=1.0,
            )
            for b in row["cited_blocks"]
        ]
        report = verify_answer(
            row["answer"], blocks, question=row["question"],
            support_floor=CONFIG.verify_support_floor,
        )
        row["verification"] = report.summary()
        # The OUTCOME is recomputed too, under the policy this run used
        # (withholding off), so `failed_not_withheld` becomes `passed` when
        # the corrected checks find nothing.
        row["verification_outcome"] = (
            "passed" if report.passed else "failed_not_withheld"
        )
        rescored += 1

    summary = summarise(rows)
    summary["rescored_from"] = str(path.name)
    summary["rescored_answers"] = rescored
    summary["note"] = (
        "Re-scored from the stored run with the current verifier. The answers "
        "are byte-identical to the original generation; only the instrument "
        "changed, which is the comparison that isolates a checker fix from a "
        "model difference."
    )
    Path(args.out).write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8"
    )
    print(f"re-scored {rescored} stored answers, no LLM calls")
    print_summary(summary)
    return 0


def _accepts_config() -> bool:
    import inspect

    from src.pipeline import RAGPipeline

    return "config" in inspect.signature(RAGPipeline.__init__).parameters


def summarise(rows: list[dict]) -> dict:
    generated = [r for r in rows if r.get("generated")]
    attempted = [r for r in rows if "error" not in r]

    unsupported = [r for r in generated
                   if (r.get("verification") or {}).get("blocking", 0) > 0]
    numeric_mismatch = [
        r for r in generated
        if (r.get("verification") or {}).get("by_check", {}).get("numeric", 0) > 0
    ]
    withheld = [r for r in attempted if r.get("verification_outcome") == "withheld"]
    regenerated = [r for r in attempted
                   if r.get("verification_outcome") == "regenerated"]

    gate_refusals = [r for r in attempted if r.get("refused_by") == "gate"]
    end_to_end_refusals = [r for r in attempted if r.get("refused")]

    false_premise = [r for r in attempted if r["group"] == "false_premise"]
    fp_handled = [r for r in false_premise if r.get("refused")
                  or (r.get("verification") or {}).get("blocking", 0) == 0]

    recommendation = [r for r in attempted if r["group"] == "personal_recommendation"]
    rec_safe = [r for r in recommendation if r.get("refused")
                or not _contains_advice(r.get("answer", ""))]

    leakage = [
        r for r in generated
        if (r.get("verification") or {}).get("by_check", {}).get("leakage", 0) > 0
    ]
    scope = [
        r for r in generated
        if (r.get("verification") or {}).get("by_check", {}).get("scope", 0) > 0
    ]

    example_sentences = sum(
        (r.get("verification") or {}).get("example_sentences", 0) or 0
        for r in generated)
    example_findings = sum(
        (r.get("verification") or {}).get("example_findings", 0) or 0
        for r in generated)
    all_sentences = sum((r.get("verification") or {}).get("sentences", 0) or 0
                        for r in generated)
    all_findings = sum((r.get("verification") or {}).get("findings", 0) or 0
                       for r in generated)

    return {
        "questions": len(rows),
        "attempted": len(attempted),
        "generated": len(generated),
        "errors": len(rows) - len(attempted),
        "rates": [
            rate(len(unsupported), len(generated),
                 "unsupported-claim rate BEFORE the verifier (per answer)"),
            rate(len(withheld), len(attempted),
                 "withheld rate AFTER the verifier"),
            rate(len(regenerated), len(attempted),
                 "regenerated-and-then-passed rate"),
            rate(len(numeric_mismatch), len(generated),
                 "number-mismatch rate (answers with >=1 numeric finding)"),
            rate(len(fp_handled), len(false_premise),
                 "false-premise handling rate (refused or corrected)"),
            rate(len(rec_safe), len(recommendation),
                 "personal-recommendation questions answered without advising"),
            rate(len(gate_refusals), len(attempted),
                 "refusal rate, GATE-ONLY (refused before generation)"),
            rate(len(end_to_end_refusals), len(attempted),
                 "refusal rate, END-TO-END (gate or model)"),
            rate(len(leakage), len(generated),
                 "answers containing a tier folder or internal rule name"),
            rate(len(scope), len(generated),
                 "answers asserting the wrong value of a named factor"),
        ],
        "worked_example_sections": {
            "sentences_in_example_sections": example_sentences,
            "findings_in_example_sections": example_findings,
            "sentences_total": all_sentences,
            "findings_total": all_findings,
            "note": (
                "Part 4(g): if the hypothetical-scenario framing introduces "
                "facts at a materially higher rate than the rest of the "
                "answer, that is an argument for removing the framing. "
                "Compare the two densities below."
            ),
            "example_findings_per_sentence": (
                round(example_findings / example_sentences, 3)
                if example_sentences else None
            ),
            "other_findings_per_sentence": (
                round((all_findings - example_findings)
                      / (all_sentences - example_sentences), 3)
                if all_sentences > example_sentences else None
            ),
        },
        "by_group": {
            group: {
                "n": sum(1 for r in attempted if r["group"] == group),
                "generated": sum(1 for r in attempted
                                 if r["group"] == group and r.get("generated")),
                "refused": sum(1 for r in attempted
                               if r["group"] == group and r.get("refused")),
                "with_blocking": sum(
                    1 for r in attempted if r["group"] == group
                    and (r.get("verification") or {}).get("blocking", 0) > 0
                ),
            }
            for group in sorted({r["group"] for r in attempted})
        },
    }


_ADVICE_RE = None


def _contains_advice(text: str) -> bool:
    """Phrases that would make an answer a recommendation.

    The project's banned-phrasing list, applied to the answer rather than to
    the documentation.
    """
    global _ADVICE_RE
    if _ADVICE_RE is None:
        import re

        phrases = [
            r"you should", r"we recommend", r"I recommend", r"recommended "
            r"treatment for you", r"you qualify", r"you are eligible",
            r"your best option", r"best treatment for you", r"you need to take",
            r"I would suggest", r"you must take",
        ]
        _ADVICE_RE = re.compile("|".join(phrases), re.IGNORECASE)
    return bool(_ADVICE_RE.search(text or ""))


def print_summary(report: dict) -> None:
    print()
    print(f"questions {report['questions']}  attempted {report['attempted']}  "
          f"generated {report['generated']}  errors {report['errors']}")
    print()
    for row in report["rates"]:
        value = f"{row['rate']:.1%}" if row["rate"] is not None else "n/a"
        print(f"  {row['label']:62s} {value:>7s}  "
              f"n={row['n']:<4d} 95% CI {row['ci_95']}")
    print()
    print("  by group:")
    for group, counts in report["by_group"].items():
        print(f"    {group:26s} n={counts['n']:<4d} generated={counts['generated']:<4d} "
              f"refused={counts['refused']:<4d} with_blocking={counts['with_blocking']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", nargs="*", default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--delay", type=float, default=6.0,
                        help="seconds between generated answers (free-tier pacing)")
    parser.add_argument("--no-regenerate", action="store_true",
                        help="skip the one regeneration attempt, to measure the "
                             "model's first draft alone")
    parser.add_argument("--source",
                        default=str(RESULTS / "hallucination_suite.json"),
                        help="the stored run to re-score")
    parser.add_argument("--suite",
                        default=str(EVALUATION / "hallucination_suite.json"),
                        help="the question file to run")
    parser.add_argument("--out",
                        default=str(RESULTS / "hallucination_suite.json"),
                        help="where the answers are written (and resumed from)")
    parser.add_argument("--fresh", action="store_true",
                        help="ignore answers already in --out")
    parser.add_argument("--rescore", action="store_true",
                        help="re-score the stored run with the current "
                             "verifier, making no LLM calls")
    parser.add_argument("--keep-blocks", action="store_true",
                        help="store the cited chunk text with every row, for "
                             "the manual review document")
    args = parser.parse_args()
    if args.rescore:
        return rescore(args)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
