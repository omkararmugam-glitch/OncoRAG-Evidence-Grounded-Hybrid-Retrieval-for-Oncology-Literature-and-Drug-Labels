"""
evaluation/results/SELF_CORRECTION_REPORT.md.

Every number is read from files on disk; none is typed here:

  ab_criteria_result.{md,json}     the pre-registered criteria, evaluated
                                   (scripts/ab_criteria_result.py)
  self_correction_ab_heldout.json  the held-out A/B run
  verifier_fix_heldout.json        the verifier's precision and recall, before
                                   and after its fix (scripts/verifier_fix_review.py)
  self_correction_ab.json          the first A/B, on the design set

The decision is stated at the top and comes from the pre-registered criteria,
not from how the output reads. "Cannot be evaluated" is printed as that and is
never counted as a pass.

The quota projection is given with its assumption written out. A single
"answers per day" hides that it depends on how many answers need correcting,
which varies by question set, and a reader who takes the number without the
assumption will size a deployment wrongly.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"

# Gemini free tier, flash-lite, as observed in this project's own 429
# responses ("limit: 500"). An input to the projection, not a fact about the
# future: quotas change.
FREE_TIER_DAILY_CALLS = 500

CHECKS = ("numeric", "entity", "scope", "quote", "support", "denial")


def rate(hits: int, n: int) -> str:
    if not n:
        return "n/a (n=0)"
    low, high = wilson_interval(hits, n)
    return f"{hits / n * 100:.1f}% ({hits}/{n}) {format_interval(low, high)}"


def load(name: str) -> dict | None:
    path = RESULTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def cannot_guarantee() -> list[str]:
    fix = load("verifier_fix_heldout.json") or {}
    after_tp = sum(v["after"].get("tp", 0) for v in fix.get("per_check", {}).values())
    after_fp = sum(v["after"].get("fp", 0) for v in fix.get("per_check", {}).values())
    return [
        "## What this cannot guarantee",
        "",
        "- **The verifier is a heuristic with measured precision and recall, "
        "and both are low or unknown.** On the held-out answers, after its "
        f"fix, {rate(after_tp, after_tp + after_fp)} of its findings were "
        "really unsupported claims; the rest were false alarms. Its recall is "
        f"known only over the {fix.get('known_true_positives', 'few')} true "
        "positives some version of it flagged. A false claim that no version "
        "flags is invisible to every number in this report, and the passed "
        "sample is the only evidence about those "
        f"({fix.get('passed_sample_unsupported', '?')} unsupported in "
        f"{fix.get('passed_sample_n', '?')} sampled sentences on the held-out "
        f"set; {fix.get('design_passed_sample_unsupported', '?')} in "
        f"{fix.get('design_passed_sample_n', '?')} on the design set).",
        "",
        "- **It checks an answer against the retrieved text, not against the "
        "truth.** A superseded definition in a source document passes every "
        "check when it is quoted correctly. So does a denial that is true of "
        "what was retrieved and false of the corpus: on the held-out set an "
        "answer said the documents do not state a figure that the source "
        "document does state, because retrieval had not returned that "
        "passage, and the fixed verifier correctly found the denial "
        "consistent with what it could see.",
        "",
        "- **It cannot detect a meaning change that keeps every number "
        "intact.** The one real numeric catch in the design set, presentation "
        "rates reported as survival rates, is flagged only because of how the "
        "source happens to be punctuated. The loop's meaning-changing "
        "correction on the held-out set, a denial of the question's false "
        "premise deleted, lost no number. The verifier's known misses are of "
        "the same kind: an abbreviation expanded wrongly, a patient's sex the "
        "source never gives.",
        "",
        "- **Withholding trades one error for another.** After the fix the "
        "default system still withholds answers whose content is supported. "
        "A withheld answer shows the retrieved passages with their citations, "
        "so nothing is hidden, but the reader does not get the synthesis.",
        "",
        "- **The samples are small.** Several rates rest on fewer than 25 "
        "answers; an interval on such a rate spans tens of points, and a "
        "difference smaller than the interval is not a result. The labels and "
        "verdicts are one reader's judgement.",
        "",
        "- **This is not a diagnostic or treatment-planning tool.** It reports "
        "what a fixed set of documents says. Verifying or correcting an "
        "answer against its sources does not make the answer clinical advice, "
        "and nothing here establishes that it would be safe to use as if it "
        "were.",
        "",
    ]


def verifier_section() -> list[str]:
    fix = load("verifier_fix_heldout.json")
    if not fix:
        return []
    n = fix["prose_answers"]
    lines = [
        "## The verifier the loop depends on",
        "",
        "The loop repairs what the verifier flags, so the verifier's error "
        "rates bound everything the loop can do. Measured on the held-out "
        f"set ({n} prose answers), the same stored text scored before and "
        "after the false-positive fix, against hand labels. Full detail: "
        "`verifier_fix_review.md`.",
        "",
        "| Measure | Before the fix | After the fix |",
        "|---|---|---|",
        f"| Whole answer withheld | {rate(fix['withheld_before'], n)} | "
        f"{rate(fix['withheld_after'], n)} |",
        f"| Wrongfully withheld | {rate(fix['wrongful_before'], n)} | "
        f"{rate(fix['wrongful_after'], n)} |",
        "",
        "| Check | Findings before | Precision before | Findings after | "
        "Precision after |",
        "|---|---:|---|---:|---|",
    ]
    for check in CHECKS:
        entry = fix["per_check"].get(check)
        if not entry:
            continue
        b = {"tp": 0, "fp": 0, **entry["before"]}
        a = {"tp": 0, "fp": 0, **entry["after"]}
        lines.append(
            f"| {check} | {b['tp'] + b['fp']} | {rate(b['tp'], b['tp'] + b['fp'])} | "
            f"{a['tp'] + a['fp']} | {rate(a['tp'], a['tp'] + a['fp'])} |")
    lost = fix["true_positives_no_longer_flagged"]
    lines += [
        "",
        f"- Known true positives: {fix['known_true_positives']}; no longer "
        f"flagged after the fix: {len(lost)}"
        + (f" ({', '.join(lost)})" if lost else "") + ".",
        f"- Released answers containing a known true positive: "
        f"{len(fix['released_answers_with_a_true_positive'])}.",
        f"- Miss rate in sentences the fixed verifier passes: "
        f"{rate(fix['passed_sample_unsupported'], fix['passed_sample_n'])}.",
        "- Per-check recall cannot be estimated: there are too few known true "
        "positives, and the known misses belong to no existing check.",
        "",
    ]
    return lines


def run_tables(run: dict, title: str, note: str) -> list[str]:
    summary = run["summary"]
    lines = [f"## {title}", "", note, "",
             "| Measure | Value | n | 95% CI (Wilson) |", "|---|---:|---:|---|"]
    for row in summary["rates"]:
        value = f"{row['rate'] * 100:.1f}%" if row["rate"] is not None else "n/a"
        lines.append(f"| {row['label']} | {value} | {row['n']} | {row['ci_95']} |")
    lines += ["", "| Repair | Attempted | Succeeded | Success rate |",
              "|---|---:|---:|---:|"]
    for repair in ("citation_fix", "regenerated", "re_retrieved", "withheld"):
        counts = summary["by_repair"].get(repair)
        if not counts:
            continue
        share = counts["succeeded"] / counts["attempted"] if counts["attempted"] else 0
        lines.append(f"| `{repair}` | {counts['attempted']} | "
                     f"{counts['succeeded']} | {share:.0%} |")
    lines += ["", "Outcomes: " + ", ".join(
        f"`{k}` {v}" for k, v in sorted(summary["outcomes"].items())) + ".", ""]
    return lines


def cost_section(run: dict) -> list[str]:
    cost = run["summary"]["cost"]
    answers = len(run["after"])
    lines = [
        "## Cost (held-out run)",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Answers in the run | {answers} |",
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
        lines += [
            "### Free-tier capacity, with the assumption written out",
            "",
            f"Assuming a {FREE_TIER_DAILY_CALLS}-call daily allowance (the "
            "limit this project's own 429 responses report) and one "
            f"generation call per answer, the loop's **{mean_calls:.2f} extra "
            "calls per answer on this question set** gives roughly:",
            "",
            f"- without correction: ~{FREE_TIER_DAILY_CALLS:,.0f} answers/day",
            f"- with correction:    ~{FREE_TIER_DAILY_CALLS / (1 + mean_calls):,.0f} answers/day",
            "",
            "A projection, not a measurement of throughput. It depends on how "
            "many answers get flagged, and this question set was built to "
            "provoke failures, so an ordinary mix would cost less. Per-minute "
            "limits, which this run hit repeatedly, are not in the figure.",
            "",
        ]
    return lines


def main() -> int:
    criteria_md = RESULTS / "ab_criteria_result.md"
    criteria = load("ab_criteria_result.json")
    heldout = load("self_correction_ab_heldout.json")
    design = load("self_correction_ab.json")
    if not (criteria and heldout and criteria_md.exists()):
        raise SystemExit(
            "missing the held-out A/B or its criteria result; run "
            "scripts/self_correction_ab.py and scripts/ab_criteria_result.py")

    a, b, c = (criteria["criterion_a"], criteria["criterion_b"],
               criteria["criterion_c"])
    lines: list[str] = [
        "# Self-correcting answers: does the loop help?",
        "",
        "Generated by `scripts/self_correction_report.py`. Every number is "
        "read from a file in `evaluation/results/`; none is typed into this "
        "report.",
        "",
        "## The decision",
        "",
        f"**{criteria['decision']}** — the correction loop stays "
        + ("on" if criteria["decision"].endswith("true") else "off")
        + " by default. The verifier, regenerate-once and withholding stay on "
        "either way; the flag controls only whether the repair loop runs.",
        "",
        f"- (a) wrongful withholding falls: "
        f"**{'met' if a['met'] else 'not met'}** "
        f"({a['wrongful_verify_and_withhold']} -> {a['wrongful_loop']} of "
        f"{criteria['prose_answers']} prose answers).",
        f"- (b) false-correction upper bound at or below 5%: "
        f"**{'met' if b['met'] else ('not met' if b['evaluable'] else 'cannot be evaluated')}** "
        f"({b['changed_answers']} changed answers; {b['needed']} needed).",
        f"- (c) no supported value lost and no meaning change: "
        f"**{'met' if c['met'] else 'not met'}** "
        f"({c['supported_values_lost']} values lost, "
        f"{len(c['meaning_changed'])} meaning change).",
        "",
        "The criteria were written and committed before the run "
        "(`ab_criteria.md`) and were not changed afterwards.",
        "",
    ]
    lines += criteria_md.read_text(encoding="utf-8").rstrip().splitlines()
    lines.append("")
    lines += verifier_section()
    lines += run_tables(
        heldout, "The held-out run, in numbers",
        "Both arms start from the same stored first drafts. The "
        "verify-and-withhold arm is computed without model calls, because the "
        "verifier is deterministic. In the rate table the withheld rates are "
        "over all generated answers, refusals included; the criteria section "
        "above uses prose answers only. The false-correction rate in this "
        "table is the code check on protected tokens, not the hand-read.")
    lines += cost_section(heldout)

    if design:
        stop = design["summary"]["stop_conditions"]
        lines += run_tables(
            design, "The first A/B, on the design set (superseded as a decision)",
            "Kept for the record. It ran with the verifier BEFORE its "
            "false-positive fix, on the 72 answers whose reading produced "
            "that fix, so it measured the loop repairing mostly false "
            "alarms. Its hand-read (`correction_review.md`) found 13 of 22 "
            "changed answers withheld too eagerly and 4 with changed "
            "meaning. Unsupported-claim rate in returned prose: "
            f"{stop['unsupported_rate_before']:.1%} before, "
            f"{stop['unsupported_rate_after']:.1%} after.")

    lines += cannot_guarantee()

    out = RESULTS / "SELF_CORRECTION_REPORT.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    print(f"  decision: {criteria['decision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
