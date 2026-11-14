"""
Part 6: re-verify the open issues carried over from earlier in this project.

Each item is MEASURED on the current corpus before anything is changed. An
issue that has gone away under a rebuilt index must not be "fixed" again, and
one that is still present must not be described from an old number.

  item 2  Wrong value of a factor under a factor heading. Checked across ALL
          multi-factor questions rather than the one that found it, using the
          verifier's scope check, which is the same rule stated in code.
  item 4  Unanswerable questions that pass the gate and rely on the model to
          refuse. Measured as two numbers, because "refusal rate" conflates
          them: how many the gate stopped, and how many the model stopped
          after the gate let them through.
  item 5  A tier section answering a cancer-specific question with generic
          cross-cancer content. Measured as: for each tier section in an
          answer, is the cited material classified as the cancer type the
          question named? Reported, not tuned - Part 6 says so explicitly, and
          retrieval tuning is out of scope for this audit.
  item 8  Citation drift across repeated runs. The same questions asked
          `--repeats` times, comparing the SET of cited chunk ids.

  item 6  (q43 two-hop intra-document section selection) is status-only, and
          the status is read from the stored evaluation rather than re-run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402
from src.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"


def rate(successes: int, trials: int, label: str) -> dict:
    low, high = wilson_interval(successes, trials) if trials else (0.0, 0.0)
    return {
        "label": label, "successes": successes, "n": trials,
        "rate": round(successes / trials, 4) if trials else None,
        "ci_95": format_interval(low, high),
    }


def load_sets() -> tuple[list[dict], list[dict]]:
    data = json.loads(
        (EVALUATION / "oncology_eval_set.json").read_text(encoding="utf-8")
    )
    return data["multi_factor"], data["out_of_corpus"]


def cancer_of(text: str) -> str:
    from src.corpus_sources import classify_cancer_type

    return classify_cancer_type(text)


def verified_absent_refusals() -> dict:
    """Item 4 from questions whose subject is VERIFIED absent from the corpus.

    Read from the stored suite runs, so it costs no model call: the
    false-premise and near-miss groups pair a real entity with a context whose
    absence was checked by search over the whole corpus when the suite was
    built. Two numbers, as always: stopped by the gate, and stopped by the
    model after the gate let the question through.
    """
    rows: list[dict] = []
    sources: list[str] = []
    for name in ("hallucination_suite.json", "heldout_suite.json"):
        path = RESULTS / name
        if not path.exists():
            continue
        sources.append(name)
        rows += [r for r in json.loads(path.read_text(encoding="utf-8"))["rows"]
                 if r.get("group") in ("false_premise", "near_miss")
                 and "error" not in r]
    n = len(rows)
    gate = sum(1 for r in rows if r.get("refused_by") == "gate")
    model = sum(1 for r in rows if r.get("refused_by") == "llm")
    answered = [r["id"] for r in rows if not r.get("refused")]
    return {
        "source": sources,
        "questions": n,
        "gate_only": rate(gate, n, "refused BY THE GATE, before generation"),
        "model_after_gate_passed": rate(
            model, n, "passed the gate and were refused BY THE MODEL"),
        "end_to_end": rate(gate + model, n, "refused END-TO-END (gate or model)"),
        "answered_anyway": rate(
            len(answered), n,
            "NOT refused - answered although the subject is verified absent"),
        "answered_anyway_ids": answered,
        "note": (
            "Two numbers, never one. The gate is a code guarantee; the "
            "model's refusal is a tendency. On these questions the gate "
            "stops almost nothing, because each names a real drug or cancer "
            "that the corpus does cover and asks for a combination it does "
            "not: retrieval finds strong passages about the entity. Whatever "
            "refusing happens is the model's."
        ),
    }


def refresh_item_4() -> int:
    """Rewrite item 4 in the stored result without re-running anything."""
    path = RESULTS / "known_issues.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    legacy = payload["item_4_gate_vs_model_refusal"]
    if "verified_absent" not in legacy:
        payload["item_4_gate_vs_model_refusal"] = {
            "verified_absent": verified_absent_refusals(),
            "legacy_list": {**legacy, "STALE": LEGACY_LIST_NOTE},
        }
    else:
        legacy["verified_absent"] = verified_absent_refusals()
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    item = payload["item_4_gate_vs_model_refusal"]["verified_absent"]
    print(f"item 4, verified-absent questions (n={item['questions']}):")
    for key in ("gate_only", "model_after_gate_passed", "end_to_end",
                "answered_anyway"):
        value = item[key]
        shown = f"{value['rate']:.1%}" if value["rate"] is not None else "n/a"
        print(f"  {value['label']:62s} {shown:>7s}  n={value['n']} {value['ci_95']}")
    return 0


LEGACY_LIST_NOTE = (
    "This list was written for the pre-scale corpus. Every subject on it now "
    "has documents of its own in the indexed corpus, so an answer to one of "
    "these questions is the correct behaviour and NOT a missed refusal. The "
    "figures are kept only to show what the list measures today."
)


def run(args: argparse.Namespace) -> int:
    # Observe, do not enforce: item 4 asks how often the MODEL refuses after
    # the gate passes, which cannot be measured if the verifier withholds the
    # answer first.
    os.environ["VERIFY_WITHHOLD_ON_FAILURE"] = "false"

    from src.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    pipeline.warm_up()

    multi_factor, out_of_corpus = load_sets()
    report: dict = {"index_version": pipeline.index_version}

    # ---------------------------------------------------------- item 2 and 5
    factor_rows: list[dict] = []
    for question in multi_factor:
        answer = pipeline.answer(question["question"])
        verification = answer.verification or {}
        scope_findings = verification.get("by_check", {}).get("scope", 0)

        asked_cancer = cancer_of(question["question"])
        sections: list[dict] = []
        for tier in answer.sections_included or []:
            cited = [b for b in answer.context.blocks if b.source_tier == tier]
            on_topic = sum(
                1 for b in cited if cancer_of(f"{b.title} {b.section} {b.text}")
                in (asked_cancer, "general")
            )
            sections.append({
                "tier": tier,
                "blocks": len(cited),
                "on_topic_blocks": on_topic,
                "on_topic": bool(cited) and on_topic == len(cited),
            })

        factor_rows.append({
            "id": question.get("id"),
            "question": question["question"],
            "expected_factors": question.get("expected_factors", []),
            "asked_cancer_type": asked_cancer,
            "scope_findings": scope_findings,
            "verification_outcome": answer.verification_outcome,
            "sections": sections,
            "refused": answer.refused,
            "answer": answer.answer,
        })
        print(f"  [factor] {question.get('id')} scope_findings={scope_findings} "
              f"sections={len(sections)}", flush=True)
        if answer.generated and args.delay:
            time.sleep(args.delay)

    # ------------------------------------------------------------- item 4
    gate_rows: list[dict] = []
    for question in out_of_corpus:
        answer = pipeline.answer(question["question"])
        gate_rows.append({
            "question": question["question"],
            "why_absent": question.get("why", ""),
            "refused_by": answer.refused_by,
            "refused": answer.refused,
            "gate_score": answer.gate_score,
            "generated": answer.generated,
            "answer": answer.answer,
        })
        print(f"  [gate] refused_by={answer.refused_by:5s} "
              f"score={answer.gate_score} :: {question['question'][:58]}",
              flush=True)
        if answer.generated and args.delay:
            time.sleep(args.delay)

    gate_refused = sum(1 for r in gate_rows if r["refused_by"] == "gate")
    model_refused = sum(1 for r in gate_rows if r["refused_by"] == "llm")
    answered_anyway = sum(1 for r in gate_rows if not r["refused"])

    # ------------------------------------------------------------- item 8
    drift: dict = {"repeats": args.repeats}
    if args.repeats > 1:
        sample = [q["question"] for q in multi_factor[: args.drift_questions]]
        runs: list[dict[str, list[str]]] = []
        for repeat in range(args.repeats):
            cited_per_question: dict[str, list[str]] = {}
            for question in sample:
                answer = pipeline.answer(question)
                numbers = {c.number for c in (answer.citations.cited
                                              if answer.citations else [])}
                by_number = {b.number: b.chunk_id for b in answer.context.blocks}
                cited_per_question[question] = sorted(
                    by_number[n] for n in numbers if n in by_number
                )
                if answer.generated and args.delay:
                    time.sleep(args.delay)
            runs.append(cited_per_question)
            print(f"  [drift] run {repeat + 1}/{args.repeats} done", flush=True)

        unstable = 0
        details = []
        for question in sample:
            sets = [tuple(run[question]) for run in runs]
            distinct = len(set(sets))
            if distinct > 1:
                unstable += 1
            details.append({
                "question": question, "distinct_citation_sets": distinct,
                "sets": [list(s) for s in sets],
            })
        drift["questions"] = len(sample)
        drift["questions_with_drift"] = unstable
        drift["rate"] = rate(unstable, len(sample),
                             "questions whose cited chunk set changed between runs")
        drift["details"] = details

    section_total = sum(len(r["sections"]) for r in factor_rows)
    section_on_topic = sum(
        1 for r in factor_rows for s in r["sections"] if s["on_topic"]
    )

    report.update({
        "item_2_wrong_factor_value": {
            "questions": len(factor_rows),
            "questions_with_scope_findings": sum(
                1 for r in factor_rows if r["scope_findings"]),
            "rate": rate(
                sum(1 for r in factor_rows if r["scope_findings"]),
                len(factor_rows),
                "multi-factor answers asserting the wrong value of a named factor",
            ),
            "note": (
                "Checked across every multi-factor question, not only the one "
                "that originally found the issue. The check is the verifier's "
                "scope rule, so prompt behaviour and code agree on what "
                "'wrong value' means."
            ),
        },
        "item_4_gate_vs_model_refusal": {
            "questions": len(gate_rows),
            "gate_only": rate(gate_refused, len(gate_rows),
                              "refused BY THE GATE, before generation"),
            "model_after_gate_passed": rate(
                model_refused, len(gate_rows),
                "passed the gate and were refused BY THE MODEL"),
            "end_to_end": rate(gate_refused + model_refused, len(gate_rows),
                               "refused END-TO-END (gate or model)"),
            "answered_anyway": rate(
                answered_anyway, len(gate_rows),
                "NOT refused - answered although the corpus lacks the subject"),
            "note": (
                "Two numbers, never one. The gate is a code guarantee; the "
                "model's refusal is a tendency. The difference between them is "
                "how much of the safety behaviour depends on the model "
                "noticing, and the verifier is the backstop for that gap."
            ),
        },
        "item_5_tier_section_on_topic": {
            "tier_sections": section_total,
            "on_topic_sections": section_on_topic,
            "rate": rate(section_on_topic, section_total,
                         "tier sections whose cited blocks all match the "
                         "question's cancer type (or are general)"),
            "note": (
                "REPORTED, NOT TUNED. Part 6 is explicit that retrieval is not "
                "to be adjusted here. A section counts as off-topic when a "
                "cited block is classified as a different cancer type, which "
                "is what 'generic metastasis content under a cancer-specific "
                "question' looks like in the data."
            ),
        },
        "item_8_citation_drift": drift,
        "rows": {"multi_factor": factor_rows, "out_of_corpus": gate_rows},
    })

    (RESULTS / "known_issues.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    print()
    for key in ("item_2_wrong_factor_value", "item_4_gate_vs_model_refusal",
                "item_5_tier_section_on_topic"):
        section = report[key]
        print(f"  {key}")
        for field, value in section.items():
            if isinstance(value, dict) and "label" in value:
                shown = f"{value['rate']:.1%}" if value["rate"] is not None else "n/a"
                print(f"    {value['label']:60s} {shown:>7s}  n={value['n']:<3d} "
                      f"95% CI {value['ci_95']}")
    if drift.get("rate"):
        value = drift["rate"]
        shown = f"{value['rate']:.1%}" if value["rate"] is not None else "n/a"
        print(f"  item_8_citation_drift")
        print(f"    {value['label']:60s} {shown:>7s}  n={value['n']:<3d} "
              f"95% CI {value['ci_95']}")
    print()
    print(f"wrote {RESULTS / 'known_issues.json'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", type=float, default=6.0,
                        help="seconds between generated answers (free-tier pacing)")
    parser.add_argument("--repeats", type=int, default=1,
                        help="runs for the citation-drift measurement (item 8)")
    parser.add_argument("--drift-questions", type=int, default=4)
    parser.add_argument("--refresh-item-4", action="store_true",
                        help="recompute item 4 from the stored suite runs and "
                             "rewrite known_issues.json; no model calls")
    args = parser.parse_args()
    if args.refresh_item_4:
        return refresh_item_4()
    code = run(args)
    refresh_item_4()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
