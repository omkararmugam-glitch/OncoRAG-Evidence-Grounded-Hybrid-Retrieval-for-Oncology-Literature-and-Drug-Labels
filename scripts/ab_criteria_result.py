"""
Evaluate the pre-registered A/B criteria (evaluation/results/ab_criteria.md)
on the held-out run, and say which were met, which failed and which could not
be evaluated.

The criteria were committed before the run. This script reads them off the
data and does not soften them: a criterion that cannot be evaluated is
reported as that, never as a pass, and the loop is the default only if all
three are met.

Inputs, all on disk:
  self_correction_ab_heldout.json            the run
  heldout_verifier_after.json                the first-draft findings
  verifier_labels_heldout.json               their hand labels (made earlier)
  correction_review_verdicts_heldout.json    the hand-read of changed answers
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402
from src.pipeline import TIER_DISCLAIMERS  # noqa: E402
from src.self_correction import WITHHELD_SECTION_TEXT  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
NEEDED_FOR_B = 73          # zero errors in 73 gives an upper bound of 5.00%
UPPER_BOUND_LIMIT = 0.05


def rate(hits: int, n: int) -> str:
    if not n:
        return "n/a (n=0)"
    low, high = wilson_interval(hits, n)
    return f"{hits / n * 100:.1f}% ({hits}/{n}) {format_interval(low, high)}"


def main() -> int:
    run = json.loads((RESULTS / "self_correction_ab_heldout.json").read_text(encoding="utf-8"))
    snapshot = {r["id"]: r for r in json.loads(
        (RESULTS / "heldout_verifier_after.json").read_text(encoding="utf-8"))["rows"]}
    labels = {e["key"]: e for e in json.loads(
        (EVALUATION / "verifier_labels_heldout.json").read_text(encoding="utf-8"))["findings"]}
    verdict_file = json.loads(
        (EVALUATION / "correction_review_verdicts_heldout.json").read_text(encoding="utf-8"))
    verdicts = {v["id"]: v for v in verdict_file["verdicts"]}

    after = [r for r in run["after"] if not r["refused"]]
    n = len(after)

    def has_true_positive(answer_id: str) -> bool:
        row = snapshot[answer_id]
        for finding in row["findings"]:
            if finding["severity"] == "unverified":
                continue
            key = "|".join([answer_id, finding["check"], finding["token"],
                            finding["sentence"]])
            if labels.get(key, {}).get("label") == "true_positive":
                return True
        return False

    # ---- arm A: verify-and-withhold, from the snapshot
    a_withheld = [r["id"] for r in after if snapshot[r["id"]]["would_withhold"]]
    a_wrongful = [i for i in a_withheld if not has_true_positive(i)]

    # ---- arm B: the loop
    b_whole = [r["id"] for r in after if r["outcome"] == "withheld"]
    b_partial = [r["id"] for r in after if r["outcome"] == "partially_withheld"]
    b_withheld = b_whole + b_partial
    b_wrongful = [i for i in b_withheld if not has_true_positive(i)]
    b_wrongful_whole = [i for i in b_wrongful if i in b_whole]

    changed = [r for r in after if r["before_text"] != r["after_text"]]
    unreviewed = [r["id"] for r in changed if r["id"] not in verdicts]
    by_verdict: dict[str, list[str]] = {}
    for row in changed:
        key = verdicts.get(row["id"], {}).get("verdict", "not_yet_reviewed")
        by_verdict.setdefault(key, []).append(row["id"])

    false_corrections = by_verdict.get("false_correction", [])
    meaning_changed = by_verdict.get("meaning_changed", [])
    removed_supported = by_verdict.get("withheld_too_eagerly", [])
    values_lost = [r["id"] for r in changed if r["false_corrections"]]

    required = list(dict.fromkeys(TIER_DISCLAIMERS.values()))
    disclaimers_lost = [
        r["id"] for r in changed
        if any(line in r["before_text"] and line not in r["after_text"]
               for line in required)]
    notice_counts = {r["id"]: r["after_text"].count(WITHHELD_SECTION_TEXT)
                     for r in changed if WITHHELD_SECTION_TEXT in r["after_text"]}

    # ---- the three criteria
    a_met = len(b_wrongful) < len(a_wrongful)
    b_evaluable = len(changed) >= NEEDED_FOR_B and not unreviewed
    b_upper = wilson_interval(len(false_corrections), len(changed))[1] if changed else 1.0
    b_met = b_evaluable and b_upper <= UPPER_BOUND_LIMIT
    c_met = not values_lost and not meaning_changed and not unreviewed
    ship = a_met and b_met and c_met

    questions = run["summary"].get("answers") or len(run["after"])
    per_question = len(changed) / len(run["after"]) if run["after"] else 0
    needed_questions = (round(NEEDED_FOR_B / per_question)
                        if per_question else None)

    lines = [
        "## The pre-registered criteria, evaluated",
        "",
        "Criteria: `evaluation/results/ab_criteria.md`, committed before this "
        "run. Held-out set: "
        f"{len(run['after'])} generated answers, {n} prose; the "
        f"{len(run['after']) - n} refusals are excluded from both arms.",
        "",
        "| Criterion | Result | Evidence |",
        "|---|---|---|",
        f"| (a) wrongful withholding falls | **{'MET' if a_met else 'NOT MET'}** | "
        f"verify-and-withhold {rate(len(a_wrongful), n)}; loop "
        f"{rate(len(b_wrongful), n)} |",
        f"| (b) false-correction upper bound at or below 5% | "
        f"**{'MET' if b_met else ('NOT MET' if b_evaluable else 'CANNOT BE EVALUATED')}** | "
        f"{len(changed)} changed answers; {NEEDED_FOR_B} are needed for the "
        f"bound to be reachable. Observed {rate(len(false_corrections), len(changed))} |",
        f"| (c) no supported value lost, no meaning change | "
        f"**{'MET' if c_met else 'NOT MET'}** | supported values lost: "
        f"{len(values_lost)}; `meaning_changed` verdicts: {len(meaning_changed)}"
        + (f" ({', '.join(meaning_changed)})" if meaning_changed else "") + " |",
        "",
        f"**Decision: SELF_CORRECTION={'true' if ship else 'false'}.** "
        + ("All three criteria are met."
           if ship else
           "The loop becomes the default only if all three are met."),
        "",
        "### (a) Wrongful withholding",
        "",
        "A withholding is wrongful when none of the answer's first-draft "
        "blocking findings is a labelled true positive. In the loop arm a "
        "partially withheld answer counts as withheld.",
        "",
        "| | Verify-and-withhold | Correction loop |",
        "|---|---|---|",
        f"| Withheld whole | {rate(len(a_withheld), n)} | {rate(len(b_whole), n)} |",
        f"| Partially withheld | n/a (whole or nothing) | {rate(len(b_partial), n)} |",
        f"| Wrongfully withheld, whole or part | {rate(len(a_wrongful), n)} | "
        f"{rate(len(b_wrongful), n)} |",
        f"| of which the whole answer | {rate(len(a_wrongful), n)} | "
        f"{rate(len(b_wrongful_whole), n)} |",
        "",
        f"The difference is {len(a_wrongful) - len(b_wrongful)} answers out of "
        f"{n}. The two intervals overlap almost entirely, so the criterion is "
        "met as written (the rate is lower) without the data showing that the "
        "loop reliably withholds less. What the loop does change is how much "
        "is lost: most of its wrongful withholdings remove one section, not "
        "the whole answer.",
        "",
        "### (b) False corrections",
        "",
        f"{len(changed)} answers were changed. With zero errors the upper 95% "
        f"bound reaches 5% only at {NEEDED_FOR_B} changed answers, so this "
        "criterion **cannot be evaluated** on this run and is not counted as "
        "met.",
        "",
        f"- At {len(changed)} changed answers per {len(run['after'])} generated "
        f"answers, {NEEDED_FOR_B} changed answers would take about "
        f"{needed_questions} questions"
        + (f", roughly {needed_questions - 162} more than the held-out set."
           if needed_questions else ".")
        + " That is more than one day of the free-tier allowance for "
        "generation alone, before the loop's own calls.",
        "- **The set was not expanded.** Criterion (c) already fails on this "
        "run, and no number of further answers can undo a failed (c), so the "
        "decision would be the same.",
        "- Two readings of 'false correction', both reported. NARROW, a "
        "rewrite that removed or altered a supported claim: "
        f"{rate(len(false_corrections), len(changed))}. STRICT, counting a "
        "section withheld although its content was supported as the removal "
        "of supported claims: "
        f"{rate(len(false_corrections) + len(removed_supported), len(changed))}. "
        "The criterion's wording ('removed or altered a claim that the cited "
        "chunks support') admits the strict reading; under it (b) would fail "
        "outright rather than be unevaluable.",
        "",
        "### (c) Supported values and meaning",
        "",
        f"- Supported numbers, units, names or stages changed or dropped, by "
        f"the code check: **{len(values_lost)}**.",
        f"- `meaning_changed` verdicts in the hand-read: "
        f"**{len(meaning_changed)}**.",
        "",
    ]
    for answer_id in meaning_changed:
        lines += [f"  - `{answer_id}`: {verdicts[answer_id]['note']}", ""]
    lines += [
        "Number preservation did not detect this, as the criteria anticipated: "
        "every number in the answer survived.",
        "",
        "### The hand-read, all changed answers",
        "",
        f"{verdict_file['method']} {verdict_file['limits']}",
        "",
        "| Verdict | Answers | Which |",
        "|---|---:|---|",
    ]
    for key, members in sorted(by_verdict.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"| `{key}` | {len(members)} | "
                     f"{', '.join(f'`{m}`' for m in members)} |")
    lines.append("")
    for row in changed:
        entry = verdicts.get(row["id"])
        if entry:
            lines.append(f"- **`{row['id']}`** ({row['outcome']}) — "
                         f"`{entry['verdict']}`. {entry['note']}")
    lines += [
        "",
        "### Reported, not criteria",
        "",
        f"- Changed answers missing a required closing disclaimer: "
        f"**{len(disclaimers_lost)}**"
        + (f" ({', '.join(disclaimers_lost)})" if disclaimers_lost else "")
        + ". The loop now restores them in code.",
        "- Withheld-section notice, occurrences per answer that has one: "
        + ", ".join(f"`{k}` {v}" for k, v in sorted(notice_counts.items()))
        + ". An answer with two withheld sections carries two notices, one "
        "where each section was.",
        "- Defects seen in the hand-read that are neither false corrections "
        "nor meaning changes: a re-retrieved block is cited but never added "
        "to the answer's Sources list (`hnum-11`, `hmix-10`); a citation fix "
        "landed in the middle of a sentence the splitter had cut at 'U.S.' "
        "(`hrec-12`); a section whose rewrite fixed a real error was withheld "
        "anyway on a verifier false positive (`hnum-21`).",
        "",
    ]

    (RESULTS / "ab_criteria_result.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    payload = {
        "prose_answers": n,
        "criterion_a": {"met": a_met, "wrongful_verify_and_withhold": len(a_wrongful),
                        "wrongful_loop": len(b_wrongful),
                        "wrongful_loop_whole": len(b_wrongful_whole),
                        "loop_whole": len(b_whole), "loop_partial": len(b_partial),
                        "verify_and_withhold_withheld": len(a_withheld)},
        "criterion_b": {"evaluable": b_evaluable, "met": b_met,
                        "changed_answers": len(changed), "needed": NEEDED_FOR_B,
                        "false_corrections_narrow": len(false_corrections),
                        "supported_sections_withheld": len(removed_supported),
                        "questions_needed_estimate": needed_questions},
        "criterion_c": {"met": c_met, "supported_values_lost": len(values_lost),
                        "meaning_changed": meaning_changed},
        "decision": "SELF_CORRECTION=true" if ship else "SELF_CORRECTION=false",
        "verdicts": {k: v for k, v in by_verdict.items()},
        "disclaimers_lost": disclaimers_lost,
        "unreviewed": unreviewed,
    }
    (RESULTS / "ab_criteria_result.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {RESULTS / 'ab_criteria_result.md'}")
    print(f"  (a) {'MET' if a_met else 'NOT MET'}: wrongful {len(a_wrongful)}/{n} -> "
          f"{len(b_wrongful)}/{n} ({len(b_wrongful_whole)} whole)")
    print(f"  (b) {'MET' if b_met else ('NOT MET' if b_evaluable else 'CANNOT BE EVALUATED')}: "
          f"{len(changed)} changed, {NEEDED_FOR_B} needed")
    print(f"  (c) {'MET' if c_met else 'NOT MET'}: values lost {len(values_lost)}, "
          f"meaning changed {meaning_changed}")
    print(f"  decision: {payload['decision']}; disclaimers lost {disclaimers_lost}; "
          f"unreviewed {unreviewed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
