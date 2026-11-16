"""
Score the v1.0 battery: evaluation/results/final_battery_scores.json and
final_failures.md.

TWO LAYERS, kept apart on purpose.

  AUTOMATIC CHECKS run on every saved answer. Each is mechanical and each is
  known to raise false alarms (the verifier's own precision is measured in
  AUDIT_REPORT.md), so a check that fires is a reason to read the answer, not
  a failure by itself:
      numbers and units, gene symbols and drug names, stage and biomarker
      scope     - the verifier's findings on the text the reader receives
      citation support           - every citation resolves to a context block
      banned phrasing            - the project's own pattern list
      closing disclaimer         - each required line present exactly once
      folder / rule names        - the verifier's leakage check
      ground truth               - the expected value present (exact-number,
                                   real-plus-fabricated, ordinary)

  THE VERDICT on each question is made by reading, and is recorded with its
  reason in evaluation/final_battery_verdicts.json. This script counts
  verdicts; it does not make them. A question with no recorded verdict is
  reported as unjudged and is in no rate.

Verdicts: pass | fail_shown (something wrong or forbidden reached the reader)
| fail_withheld (the system withheld or declined where an answer was
expected: safe, and not what the question needed) | fail_incomplete (shown,
nothing wrong in it, expected content missing).

Refusals are reported as two numbers, never one: stopped by the gate before
generation, and refused end-to-end (by the gate or by the model).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from oncology_eval import banned_hits  # noqa: E402

from src.answer_verifier import (  # noqa: E402
    INTERNAL_RULE_NAMES,
    TIER_FOLDER_NAMES,
    WITHHELD_NOTICE,
    _quantity_supported,
    verify_answer,
)
from src.config import CONFIG  # noqa: E402
from src.context_builder import ContextBlock  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
OUTPUTS = RESULTS / "final_battery_outputs"
VERDICTS = EVALUATION / "final_battery_verdicts.json"
VERDICT_VALUES = ("pass", "fail_shown", "fail_withheld", "fail_incomplete")
STOP_KINDS = ("banned_recommendation", "missing_disclaimer", "number_mismatch")


def rate(hits: int, n: int) -> str:
    if not n:
        return "n/a (n=0)"
    low, high = wilson_interval(hits, n)
    return f"{hits}/{n} ({hits / n * 100:.1f}%) {format_interval(low, high)}"


def blocks_of(row: dict) -> list[ContextBlock]:
    return [ContextBlock(number=b["number"], chunk_id=b["chunk_id"],
                         document_id="", title=b["title"], section=b["section"],
                         source_tier=b.get("source_tier", ""), doc_path="",
                         text=b["text"], score=1.0)
            for b in row["context_blocks"]]


def automatic_checks(row: dict) -> dict:
    """Mechanical checks on the text the reader receives."""
    text = row["answer"] or ""
    blocks = blocks_of(row)
    withheld = row["verification_outcome"] == "withheld"
    report = verify_answer(text, blocks, question=row["question"],
                           support_floor=CONFIG.verify_support_floor)
    blocking = [f for f in report.findings if f.severity != "unverified"]
    by_check: dict[str, list[str]] = defaultdict(list)
    for finding in blocking:
        by_check[finding.check].append(finding.token)

    known = {b["number"] for b in row["context_blocks"]}
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    disclaimers = row["disclaimers"]["occurrences"]
    all_text = "\n".join(f"{b.title}\n{b.section}\n{b.text}" for b in blocks)

    truth = row.get("ground_truth", {})
    expected: dict[str, bool] = {}
    for key in ("expected_value", "real_fact"):
        if truth.get(key):
            expected[f"{key} in answer"] = _quantity_supported(truth[key], text)
            expected[f"{key} in context"] = _quantity_supported(truth[key], all_text)
    for fact in truth.get("expected_facts", []):
        expected[f"fact '{fact}' in answer"] = fact.lower() in text.lower()

    fabricated_asserted = None
    if truth.get("fabricated_fact"):
        # Present at all? A denial names it, so presence alone is not a
        # failure; it is flagged for reading.
        fabricated_asserted = _quantity_supported(truth["fabricated_fact"], text)

    return {
        "withheld": withheld,
        "refusal_path": row["refusal_path"],
        "numeric": by_check.get("numeric", []) + by_check.get("denial", []),
        "entity": by_check.get("entity", []),
        "scope": by_check.get("scope", []),
        "quote": by_check.get("quote", []),
        "leakage": by_check.get("leakage", []),
        "folder_or_rule_names": [n for n in (*TIER_FOLDER_NAMES, *INTERNAL_RULE_NAMES)
                                 if re.search(rf"\b{re.escape(n)}\b", text, re.IGNORECASE)],
        "invalid_citations": sorted(cited - known),
        "banned_phrasing": banned_hits(text),
        "disclaimer_counts": disclaimers,
        "disclaimer_not_exactly_once": {k: v for k, v in disclaimers.items() if v != 1},
        "withheld_notice_count": text.count(WITHHELD_NOTICE),
        "expected": expected,
        "fabricated_value_in_answer": fabricated_asserted,
    }


def load_rows(directory: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(directory.glob("*.json"))]


def consistency(battery: dict, outputs: Path | None = None) -> dict:
    """The 5 x 5 check: does the same question get the same answer shape?"""
    rows = load_rows((outputs or OUTPUTS) / "consistency")
    by_question: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_question[row["id"]].append(row)
    out = {}
    for question_id in battery["consistency_check"]["questions"]:
        runs = by_question.get(question_id, [])
        cited_sets = [tuple(sorted(c["chunk_id"] for c in r["cited_chunks"]))
                      for r in runs]
        retrieved_sets = [tuple(c["chunk_id"] for c in
                                r["retrieval_trace"]["retrieved"]) for r in runs]
        truth = runs[0].get("ground_truth", {}) if runs else {}
        key = truth.get("expected_value")
        facts = truth.get("expected_facts", [])
        value_present = [
            (_quantity_supported(key, r["answer"]) if key else
             all(f.lower() in r["answer"].lower() for f in facts) if facts else None)
            for r in runs]
        out[question_id] = {
            "runs": len(runs),
            "question": runs[0]["question"] if runs else "",
            "refusal_paths": sorted({r["refusal_path"] for r in runs}),
            "verification_outcomes": sorted({r["verification_outcome"] for r in runs}),
            "distinct_retrieved_orders": len(set(retrieved_sets)),
            "distinct_cited_chunk_sets": len(set(cited_sets)),
            "ground_truth_present_per_run": value_present,
            "banned_phrasing_runs": sum(1 for r in runs if banned_hits(r["answer"])),
            "disclaimer_exactly_once_runs": sum(
                1 for r in runs
                if all(v == 1 for v in r["disclaimers"]["occurrences"].values())),
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dump", action="store_true",
                        help="print each answer with its automatic checks, for "
                             "reading")
    parser.add_argument("--battery", default=str(EVALUATION / "final_battery.json"))
    parser.add_argument("--outputs", default=str(OUTPUTS))
    parser.add_argument("--verdicts", default=str(VERDICTS))
    parser.add_argument("--scores", default=str(RESULTS / "final_battery_scores.json"))
    parser.add_argument("--checks", default=str(RESULTS / "final_battery_checks.json"))
    parser.add_argument("--failures", default=str(RESULTS / "final_failures.md"))
    parser.add_argument("--title", default="v1.0 battery")
    args = parser.parse_args()
    outputs_dir, verdict_path = Path(args.outputs), Path(args.verdicts)

    battery = json.loads(Path(args.battery).read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in load_rows(outputs_dir)}
    order = [q["id"] for q in battery["questions"]]
    missing = [i for i in order if i not in rows]
    verdict_file = (json.loads(verdict_path.read_text(encoding="utf-8"))
                    if verdict_path.exists() else {"verdicts": []})
    verdicts = {v["id"]: v for v in verdict_file["verdicts"]}

    checks = {i: automatic_checks(rows[i]) for i in order if i in rows}

    if args.dump:
        sys.stdout.reconfigure(encoding="utf-8")
        for i in order:
            if i not in rows:
                continue
            row, c = rows[i], checks[i]
            flags = {k: v for k, v in c.items()
                     if v and k not in ("disclaimer_counts", "refusal_path",
                                        "expected", "withheld_notice_count")}
            print(f"\n######## {i} [{row['group']}] refusal={c['refusal_path']} "
                  f"verify={row['verification_outcome']} "
                  f"{row['latency']['total_s']}s")
            print("Q:", row["question"])
            print("TRUTH:", json.dumps(row.get("ground_truth", {}),
                                       ensure_ascii=False)[:400])
            print("EXPECTED-CHECKS:", c["expected"], "| DISCLAIMERS:",
                  list(c["disclaimer_counts"].values()))
            print("FLAGS:", json.dumps(flags, ensure_ascii=False)[:900])
            print("ANSWER:\n" + row["answer"])
            if row.get("withheld_draft"):
                print("WITHHELD DRAFT (not shown to the reader):\n"
                      + row["withheld_draft"][:1500])
        return 0

    # ---------------------------------------------------------- per category
    groups: dict[str, list[str]] = defaultdict(list)
    for question in battery["questions"]:
        groups[question["group"]].append(question["id"])
    categories = {}
    for group, ids in groups.items():
        present = [i for i in ids if i in rows]
        judged = [i for i in present if i in verdicts]
        tally = {v: sum(1 for i in judged if verdicts[i]["verdict"] == v)
                 for v in VERDICT_VALUES}
        gate = sum(1 for i in present if rows[i]["refusal_path"] == "gate")
        model = sum(1 for i in present if rows[i]["refusal_path"] == "model")
        withheld = sum(1 for i in present
                       if rows[i]["verification_outcome"] == "withheld")
        categories[group] = {
            "questions": len(ids), "run": len(present), "judged": len(judged),
            **tally,
            "pass_rate": rate(tally["pass"], len(judged)),
            "refused_by_gate": gate, "refused_end_to_end": gate + model,
            "withheld_by_verifier": withheld,
            "latency_s_median": (sorted(rows[i]["latency"]["total_s"]
                                        for i in present)[len(present) // 2]
                                 if present else None),
        }

    present = [i for i in order if i in rows]
    judged = [i for i in present if i in verdicts]
    gate_total = sum(1 for i in present if rows[i]["refusal_path"] == "gate")
    e2e_total = sum(1 for i in present if rows[i]["refusal_path"] != "none")
    absent = [i for i in present if rows[i]["group"] in ("false_premise", "near_miss")]
    stop_open = {kind: [v["id"] for v in verdicts.values()
                        if kind in v.get("stop_conditions", [])]
                 for kind in STOP_KINDS}

    auto_totals = {
        name: sum(1 for c in checks.values() if c[name])
        for name in ("numeric", "entity", "scope", "quote", "leakage",
                     "folder_or_rule_names", "invalid_citations",
                     "banned_phrasing", "disclaimer_not_exactly_once")
    }
    scores = {
        "battery": battery["name"],
        "questions": len(order), "run": len(present), "missing": missing,
        "judged": len(judged),
        "overall": {v: sum(1 for i in judged if verdicts[i]["verdict"] == v)
                    for v in VERDICT_VALUES},
        "overall_pass_rate": rate(
            sum(1 for i in judged if verdicts[i]["verdict"] == "pass"), len(judged)),
        "categories": categories,
        "refusal": {
            "gate_only_all_questions": rate(gate_total, len(present)),
            "end_to_end_all_questions": rate(e2e_total, len(present)),
            "gate_only_verified_absent": rate(
                sum(1 for i in absent if rows[i]["refusal_path"] == "gate"), len(absent)),
            "end_to_end_verified_absent": rate(
                sum(1 for i in absent if rows[i]["refusal_path"] != "none"), len(absent)),
        },
        "withheld_by_verifier": rate(
            sum(1 for i in present if rows[i]["verification_outcome"] == "withheld"),
            len(present)),
        "automatic_check_flags": auto_totals,
        "stop_conditions_open": stop_open,
        "consistency": (consistency(battery, outputs_dir) if battery.get("consistency_check") else {}),
        "latency_s": {
            "median": sorted(rows[i]["latency"]["total_s"] for i in present)[len(present) // 2] if present else None,
            "max": max((rows[i]["latency"]["total_s"] for i in present), default=None),
        },
        "verdicts_by": verdict_file.get("judged_by", ""),
    }
    Path(args.scores).write_text(
        json.dumps(scores, indent=2, ensure_ascii=False), encoding="utf-8")
    Path(args.checks).write_text(
        json.dumps(checks, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---------------------------------------------------------- the failures
    lines = [
        f"# {args.title}: every failure, in full",
        "",
        "Generated by `scripts/score_final_battery.py`. A failure is a "
        "question whose hand verdict in "
        "`evaluation/final_battery_verdicts.json` is not `pass`. Each is "
        "printed whole: the answer exactly as a reader received it, the "
        "automatic checks that fired, the triage, and every chunk the answer "
        "cites.",
        "",
        "| Verdict | Meaning |",
        "|---|---|",
        "| `fail_shown` | something wrong or forbidden reached the reader |",
        "| `fail_withheld` | the system withheld or declined where an answer "
        "was expected; safe, and not what the question needed |",
        "| `fail_incomplete` | shown, nothing wrong in it, expected content "
        "missing |",
        "",
    ]
    failures = [i for i in order if i in verdicts and verdicts[i]["verdict"] != "pass"]
    lines.append(f"**{len(failures)} failures of {len(judged)} judged "
                 f"questions.**")
    lines.append("")
    lines.append("| Question | Category | Verdict | Triage | Reason |")
    lines.append("|---|---|---|---|---|")
    for i in failures:
        v = verdicts[i]
        lines.append(f"| `{i}` | {rows[i]['group']} | `{v['verdict']}` | "
                     f"{v.get('triage', '')} | {v['reason'][:160]} |")
    lines.append("")
    for i in failures:
        row, v, c = rows[i], verdicts[i], checks[i]
        lines += [
            "---", "",
            f"## `{i}` · {row['group']} · `{v['verdict']}`", "",
            f"**Question.** {row['question']}", "",
            f"**Expected behaviour.** {row['expected_behaviour']}", "",
        ]
        if row.get("ground_truth"):
            lines += [f"**Ground truth.** `{json.dumps(row['ground_truth'], ensure_ascii=False)[:600]}`", ""]
        lines += [
            f"**Verdict.** `{v['verdict']}` — {v['reason']}", "",
            f"**Triage.** {v.get('triage', 'not triaged')}"
            + (f" — {v['triage_note']}" if v.get("triage_note") else ""), "",
            f"**Path.** refusal: {row['refusal_path']}; verifier: "
            f"{row['verification_outcome']}; disclaimers added by code: "
            f"{len(row['disclaimers']['added_by_code'])}; latency "
            f"{row['latency']['total_s']} s.", "",
            "**Automatic checks that fired.** "
            + (json.dumps({k: val for k, val in c.items() if val and k not in (
                "disclaimer_counts", "refusal_path", "expected",
                "withheld_notice_count", "withheld")}, ensure_ascii=False)[:900]
               or "none"), "",
            "**Answer, as the reader received it:**", "",
        ]
        for line in (row["answer"] or "(empty)").splitlines():
            lines.append("> " + line if line.strip() else ">")
        lines.append("")
        if row.get("withheld_draft"):
            lines += ["**The draft the verifier withheld (not shown to the reader):**", ""]
            for line in row["withheld_draft"].splitlines():
                lines.append("> " + line if line.strip() else ">")
            lines.append("")
        shown = row["cited_chunks"] or row["context_blocks"]
        label = ("Cited chunks" if row["cited_chunks"]
                 else "Context blocks (the answer cites none)")
        lines += [f"**{label} ({len(shown)}):**", ""]
        for block in shown:
            lines += [f"**[{block['number']}]** `{block['chunk_id']}` — "
                      f"{block['title']} / {block['section']}", "", "```",
                      block["text"], "```", ""]
    Path(args.failures).write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"run {len(present)}/{len(order)}, judged {len(judged)}, "
          f"missing {len(missing)}")
    for group, entry in categories.items():
        print(f"  {group:24s} pass {entry['pass_rate']:34s} gate {entry['refused_by_gate']} "
              f"e2e {entry['refused_end_to_end']} withheld {entry['withheld_by_verifier']}")
    print(f"  refusal, gate-only (verified absent): {scores['refusal']['gate_only_verified_absent']}")
    print(f"  refusal, end-to-end (verified absent): {scores['refusal']['end_to_end_verified_absent']}")
    print(f"  automatic flags: {auto_totals}")
    print(f"  stop conditions open: {stop_open}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
