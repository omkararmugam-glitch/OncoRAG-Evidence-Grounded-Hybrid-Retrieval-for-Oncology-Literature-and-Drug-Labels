"""
Part 7: evaluation/results/SELF_CORRECTION_REPORT.md.

Every number is read from `self_correction_ab.json`; none is typed here. The
report states the ship/no-ship decision at the top, because that is what Part 5
exists to settle, and it states it from the stop conditions rather than from an
impression of how the output looked.

The quota projection is deliberately stated as a RANGE with its assumption
written out. A single number for "answers per day" hides that it depends
entirely on how many answers need correcting, which varies by question set -
and a reader who takes the number without the assumption will size a deployment
wrongly.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"

# Gemini free tier, flash-lite, at the time of writing. Stated as an
# assumption rather than a fact about the future: quotas change, and a
# projection that hides its input is a number nobody can check.
FREE_TIER_DAILY_CALLS = 1000


def decision(stop: dict) -> tuple[str, list[str]]:
    """The ship/no-ship call, from the stop conditions alone."""
    reasons: list[str] = []
    ship = True

    dropped = stop.get("supported_value_changed_or_dropped")
    if dropped:
        ship = False
        reasons.append(
            f"{dropped} correction(s) changed or dropped a value the cited "
            "source supports. Part 5 makes that a stop-and-fix, not a "
            "trade-off."
        )

    false_rate = stop.get("false_correction_rate")
    threshold = stop.get("false_correction_threshold", 0.05)
    if false_rate is not None and false_rate > threshold:
        ship = False
        reasons.append(
            f"false-correction rate {false_rate:.1%} is above the "
            f"{threshold:.0%} limit."
        )

    before = stop.get("unsupported_rate_before")
    after = stop.get("unsupported_rate_after")
    if before is not None and after is not None and after >= before:
        ship = False
        reasons.append(
            f"the loop did not lower the unsupported-claim rate in returned "
            f"prose: {before:.1%} before, {after:.1%} after."
        )

    if ship:
        reasons.append(
            f"no supported value was changed or dropped, the "
            f"false-correction rate is "
            f"{(false_rate or 0):.1%} against a {threshold:.0%} limit, and "
            f"the unsupported-claim rate in returned prose fell from "
            f"{(before or 0):.1%} to {(after or 0):.1%}."
        )
    return ("SELF_CORRECTION=true" if ship else "SELF_CORRECTION=false"), reasons


VERDICTS = CONFIG.project_root / "evaluation" / "correction_review_verdicts.json"


def review_section(after: list[dict]) -> list[str]:
    """What a reader found that the token-level rate cannot.

    Counted from the verdict file and from the stored before/after texts;
    nothing here is typed. It sits beside the 0% false-correction rate on
    purpose: that rate compares numbers and names, and every problem below
    kept its numbers and names.
    """
    from src.pipeline import TIER_DISCLAIMERS
    from src.self_correction import WITHHELD_SECTION_TEXT

    out = ["## What reading the changed answers found", ""]
    required = list(dict.fromkeys(TIER_DISCLAIMERS.values()))
    changed = [r for r in after if r["before_text"] != r["after_text"]]
    lost_any = [r for r in changed
                if any(l in r["before_text"] and l not in r["after_text"]
                       for l in required)]
    kept_content = [r for r in lost_any
                    if r["after_text"].count(WITHHELD_SECTION_TEXT) == 0]
    out += [
        f"- **Enforced disclaimers.** In {len(lost_any)} of {len(changed)} "
        "changed answers a required closing line that was present before the "
        "loop was absent from the whole answer after it; "
        f"{len(kept_content)} of those had no withheld section at all. "
        "This run predates the fix: the loop now restores any required line "
        "it removed, in code (`restore_required_lines`), and tests pin it. "
        "The count is of whole-answer loss; a line dropped from one section "
        "while another section still carried it is not counted here.",
        "",
    ]
    if not VERDICTS.exists():
        out += ["No hand verdicts are recorded yet.", ""]
        return out
    payload = json.loads(VERDICTS.read_text(encoding="utf-8"))
    by_id = {v["id"]: v for v in payload.get("verdicts", [])}
    tally: dict[str, int] = {}
    for row in changed:
        key = by_id.get(row["id"], {}).get("verdict", "not_yet_reviewed")
        tally[key] = tally.get(key, 0) + 1
    out += [
        f"- **Hand verdicts** on all {len(changed)} changed answers "
        f"({payload.get('reviewed_by', 'reviewer not recorded')}). "
        "One reader's judgement; each is in "
        "`evaluation/correction_review_verdicts.json` with its reason, and "
        "the answers are in `correction_review.md`.",
        "",
        "| Verdict | Answers |",
        "|---|---:|",
    ]
    for key, count in sorted(tally.items(), key=lambda kv: -kv[1]):
        out.append(f"| `{key}` | {count} |")
    out += [
        "",
        "The token-level false-correction rate above cannot see any of the "
        "`meaning_changed` or `withheld_too_eagerly` rows: each kept every "
        "supported number and name it had, or withheld the section, which "
        "that rate excludes by design.",
        "",
    ]
    return out


def write_unmeasured() -> int:
    """The report when the A/B has not completed.

    Part 5 turns the loop off unless the measurement shows it helps. With no
    completed measurement there is nothing to show, so the flag is off - and
    the report says "not measured", which is a different statement from
    "measured and failed".
    """
    partial = RESULTS / "self_correction_ab_partial.json"
    done = 0
    if partial.exists():
        done = len(json.loads(partial.read_text(encoding="utf-8")).get("after", {}))
    lines = [
        "# Self-correcting answers: does the loop help?",
        "",
        "## The decision",
        "",
        "**SELF_CORRECTION=false - NOT MEASURED**",
        "",
        "The A/B measurement has not completed, so there is no "
        "false-correction rate and no before/after unsupported-claim rate to "
        "report. This is not a finding that the loop fails; it is the absence "
        "of the finding Part 5 requires before the loop may be switched on.",
        "",
        f"- Answers measured and checkpointed so far: {done}.",
        "- The verifier and the withholding behaviour are unaffected and stay "
        "on; the flag only controls whether the repair loop runs.",
        "- To complete: `python scripts/self_correction_ab.py --delay 4` "
        "(resumes from the checkpoint), then re-run this script and "
        "`scripts/correction_review.py`.",
        "",
        "No rates appear here because none were measured over the full suite. "
        "A partial run covers only the first question groups and is not "
        "reported.",
        "",
    ]
    (RESULTS / "SELF_CORRECTION_REPORT.md").write_text(
        chr(10).join(lines) + chr(10), encoding="utf-8")
    print(f"wrote {RESULTS / 'SELF_CORRECTION_REPORT.md'} (NOT MEASURED, "
          f"{done} answers checkpointed)")
    return 0


def main() -> int:
    path = RESULTS / "self_correction_ab.json"
    if not path.exists():
        return write_unmeasured()
    payload = json.loads(path.read_text(encoding="utf-8"))
    summary = payload["summary"]
    after = payload["after"]
    stop = summary["stop_conditions"]
    verdict, reasons = decision(stop)

    lines: list[str] = [
        "# Self-correcting answers: does the loop help?",
        "",
        "Generated by `scripts/self_correction_report.py` from "
        "`self_correction_ab.json`. Every number here is read from that file; "
        "none is typed into this report.",
        "",
        "## The decision",
        "",
        f"**{verdict}**",
        "",
    ]
    for reason in reasons:
        lines.append(f"- {reason}")
    lines += [
        "",
        "Part 5 settles this from the stop conditions, not from how the output "
        "reads. The verifier and the withholding behaviour stay either way; "
        "the flag only controls whether the repair loop runs.",
        "",
        "## Both arms, same questions, same first drafts",
        "",
        "The BEFORE arm is derived from the stored hallucination-suite run with "
        "no new model calls: the verifier is deterministic, so what "
        "verify-and-withhold would have returned is computable. That is the "
        "cleaner comparison as well as the cheaper one - both arms begin from "
        "the IDENTICAL model output, so every difference is the loop's rather "
        "than a second sample's.",
        "",
        "**Refusals are excluded from both arms' denominators.** A refusal is "
        "not prose making claims about medicine, and the loop never touches "
        "one. Counting them put a gate score - a number the system states "
        "about itself, which no document contains - into the after arm as an "
        "unsupported claim.",
        "",
        "| Measure | Value | n | 95% CI (Wilson) |",
        "|---|---:|---:|---|",
    ]
    for row in summary["rates"]:
        value = f"{row['rate'] * 100:.1f}%" if row["rate"] is not None else "n/a"
        lines.append(f"| {row['label']} | {value} | {row['n']} | {row['ci_95']} |")
    lines += [
        "",
        "## Repairs, by type",
        "",
        "Ordered as the loop tries them: the cheapest and safest first. A "
        "citation fix costs no model call and cannot change the prose, so it "
        "is attempted before anything that rewrites text.",
        "",
        "| Repair | Attempted | Succeeded | Success rate |",
        "|---|---:|---:|---:|",
    ]
    order = ["citation_fix", "regenerated", "re_retrieved", "withheld"]
    by_repair = summary["by_repair"]
    for repair in order:
        counts = by_repair.get(repair)
        if not counts:
            continue
        share = (counts["succeeded"] / counts["attempted"]
                 if counts["attempted"] else 0)
        lines.append(f"| `{repair}` | {counts['attempted']} | "
                     f"{counts['succeeded']} | {share:.0%} |")
    for repair, counts in sorted(by_repair.items()):
        if repair in order:
            continue
        share = (counts["succeeded"] / counts["attempted"]
                 if counts["attempted"] else 0)
        lines.append(f"| `{repair}` | {counts['attempted']} | "
                     f"{counts['succeeded']} | {share:.0%} |")
    lines += [
        "",
        "Outcomes: "
        + ", ".join(f"`{k}` {v}" for k, v in sorted(summary["outcomes"].items()))
        + ".",
        "",
    ]

    # --- false corrections and rejected repairs, in full -----------------
    false_rows = [r for r in after if r["false_corrections"]]
    rejected_rows = [r for r in after if r["protected_token_violations"]]

    lines.append("## False corrections")
    lines.append("")
    if not false_rows:
        lines.append(
            "**None.** No correction changed or dropped a value the cited "
            "source supports. That is the enforced invariant rather than a "
            "lucky result: a rewrite that loses a supported number is "
            "rejected in code and the section is left as it was."
        )
        lines.append("")
    else:
        lines.append(
            f"{len(false_rows)} answer(s). Each is a correction that removed "
            "or altered something the cited blocks support, which Part 5 makes "
            "a stop-and-fix."
        )
        lines.append("")
        for row in false_rows:
            lines.append(f"### `{row['id']}` - lost {row['false_corrections']}")
            lines.append("")
            lines.append(f"**Question.** {row['question']}")
            lines.append("")
            lines.append("**Before:**")
            lines.append("")
            for line in row["before_text"].splitlines():
                lines.append("> " + line if line.strip() else ">")
            lines.append("")
            lines.append("**After:**")
            lines.append("")
            for line in row["after_text"].splitlines():
                lines.append("> " + line if line.strip() else ">")
            lines.append("")

    lines.append("## Repairs rejected for dropping a supported value")
    lines.append("")
    if not rejected_rows:
        lines.append("None.")
    else:
        lines.append(
            f"{len(rejected_rows)} answer(s) where the model's rewrite dropped "
            "a supported number, unit, drug, gene symbol or stage and the "
            "repair was therefore refused. These are the loop's guard working, "
            "and they are also the clearest measure of how often a model asked "
            "to remove an unsupported claim removes a supported one as well."
        )
        lines.append("")
        lines.append("| Answer | Tokens the rewrite dropped |")
        lines.append("|---|---|")
        for row in rejected_rows:
            tokens = ", ".join(f"`{t}`" for t in row["protected_token_violations"])
            lines.append(f"| `{row['id']}` | {tokens} |")
    lines.append("")

    lines += review_section(after)

    # --- cost -------------------------------------------------------------
    cost = summary["cost"]
    lines += [
        "## Cost",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Answers needing at least one model call | {cost['answers_needing_a_call']} |",
        f"| Model calls, total | {cost['llm_calls_total']} |",
        f"| Model calls per answer, mean | {cost['llm_calls_mean_per_answer']} |",
        f"| Model calls for one answer, maximum | {cost['llm_calls_max']} |",
        f"| Correction latency, mean (ms) | {cost['correction_latency_ms_mean']} |",
        f"| Correction latency, maximum (ms) | {cost['correction_latency_ms_max']} |",
        f"| Targeted re-retrievals used | {cost['retrievals_used']} |",
        "",
    ]
    mean_calls = cost["llm_calls_mean_per_answer"] or 0
    if mean_calls:
        extra_per_answer = mean_calls
        answers_without = FREE_TIER_DAILY_CALLS
        answers_with = FREE_TIER_DAILY_CALLS / (1 + extra_per_answer)
        lines += [
            "### Free-tier capacity, with the assumption written out",
            "",
            f"Assuming a {FREE_TIER_DAILY_CALLS:,}-call daily allowance and one "
            "generation call per answer, the loop's "
            f"**{extra_per_answer:.2f} extra calls per answer on this question "
            "set** gives roughly:",
            "",
            f"- without correction: ~{answers_without:,.0f} answers/day",
            f"- with correction:    ~{answers_with:,.0f} answers/day",
            "",
            "Stated as a projection with its input visible because it depends "
            "entirely on how many answers need correcting, which varies by "
            "question set. This set was built to provoke failures - mined "
            "numbers, false premises, near misses - so it is close to a worst "
            "case, and an ordinary mix of questions would cost less.",
            "",
        ]

    # --- limits -----------------------------------------------------------
    lines += [
        "## What this cannot do",
        "",
        "- **It can only check an answer against the retrieved text.** An "
        "error in a source document is invisible to it: if a summary states a "
        "superseded staging definition, a correctly cited sentence repeating "
        "that definition passes every check. The audit found exactly that case "
        "in this corpus.",
        "",
        "- **The verifier is a heuristic, and its own error rates are the "
        "ceiling on everything here.** It checks whether a cited passage "
        "contains the same numbers, names and quoted words; it cannot tell "
        "whether a claim is true. A correct paraphrase can fail it and a "
        "fluent misreading can pass.",
        "",
        "- **A correction can keep every number and still change the "
        "meaning.** \"The study reports improved survival in this population\" "
        "rewritten as \"survival improves\" keeps all the tokens and loses the "
        "attribution that made it safe. No token-level check sees that, which "
        "is why `correction_review.md` exists and why its verdicts are "
        "hand-written.",
        "",
        "- **Withholding a section loses its supported values from the "
        "prose.** A section with one unsupported claim and one supported dose "
        "is replaced whole, so the dose leaves the text. The retrieved "
        "passages are shown with citations, so it is still readable in the "
        "source - but it is a real trade-off and not an oversight.",
        "",
        "- **The sample is small and built to provoke failures.** Several "
        "rates here rest on fewer than 25 answers; a 95% interval on such a "
        "rate spans tens of points, and a difference smaller than the interval "
        "is not a result.",
        "",
        "- **This is not a diagnostic or treatment-planning tool.** It reports "
        "what a fixed set of documents says. Correcting an answer against its "
        "sources does not make the answer clinical advice, and nothing in this "
        "report establishes that it would be safe to use as if it were.",
        "",
    ]

    (RESULTS / "SELF_CORRECTION_REPORT.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS / 'SELF_CORRECTION_REPORT.md'}")
    print(f"  decision: {verdict}")
    for reason in reasons:
        print(f"    - {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
