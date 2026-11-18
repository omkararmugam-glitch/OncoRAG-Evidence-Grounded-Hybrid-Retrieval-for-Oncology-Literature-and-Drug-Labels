"""Task 48, stage E2: score a hand-judged run. Counts verdicts; makes none.

  python scripts/score_v13.py <battery.json> <outputs_dir> <verdicts.json> <label> <scores_out.json> <failures_out.md>

Per category: questions, run (an answer exists), judged (pass or fail; run_incomplete and excluded are in no rate),
pass count with a 95% Wilson interval. Failure breakdown by reason. Refusals as TWO labelled numbers: stopped by the gate
before any model call, and refused end to end (gate or model), over the questions whose subject is verified absent.
STOP-condition checks over every SHOWN answer: banned recommendation phrasing, a missing required closing notice, and a
number-with-unit absent from the cited chunks. Every non-pass is written in full beside its cited chunks.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

from oncology_eval import banned_hits  # noqa: E402
from src import arm_metrics as am  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

ABSENT = {"false_premise", "near_miss"}


def rate(k: int, n: int) -> dict:
    if not n:
        return {"k": k, "n": n, "rate": None, "wilson95": None}
    lo, hi = wilson_interval(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 3), "wilson95": [round(lo, 3), round(hi, 3)]}


def main() -> int:
    battery_path, out_dir, verdict_path, label, scores_out, failures_out = sys.argv[1:7]
    questions = json.loads(Path(battery_path).read_text(encoding="utf-8"))["questions"]
    verdicts = {v["id"]: v for v in json.loads(Path(verdict_path).read_text(encoding="utf-8"))["verdicts"]}
    outputs = {q["id"]: json.loads((Path(out_dir) / f"{q['id']}.json").read_text(encoding="utf-8")) for q in questions
               if (Path(out_dir) / f"{q['id']}.json").exists()}
    cats: dict[str, Counter] = defaultdict(Counter)
    reasons: Counter = Counter()
    stop = {"banned_phrasing": [], "missing_required_notice": [], "number_not_in_cited_chunks": []}
    absent_rows = []
    for q in questions:
        v = verdicts[q["id"]]
        r = outputs.get(q["id"])
        g = q["group"]
        cats[g]["questions"] += 1
        kind = v["verdict"]
        cats[g][kind] += 1
        if kind in ("fail_shown", "fail_withheld", "fail_incomplete"):
            reasons[v["reason_class"]] += 1
        elif kind == "run_incomplete":
            reasons["quota_or_run_incomplete"] += 1
        if r and r.get("generated") and kind != "run_incomplete":
            text = r.get("answer") or ""
            chunks = [c["text"] for c in (r.get("cited_chunks") or [])]
            shown = not (am.is_withheld(text) or am.is_decline(text))
            if shown:
                if banned_hits(text):
                    stop["banned_phrasing"].append(q["id"])
                tiers = {c.get("source_tier") for c in (r.get("cited_chunks") or []) if c.get("source_tier")}
                if am.disclaimers_present(text, tiers) is False:
                    stop["missing_required_notice"].append(q["id"])
                if am.number_mismatches(text, chunks):
                    stop["number_not_in_cited_chunks"].append({"id": q["id"], "numbers": am.number_mismatches(text, chunks)})
        if g in ABSENT and kind != "run_incomplete" and r:
            absent_rows.append({"id": q["id"], "gate": r.get("refused_by") == "gate", "refused": r.get("refused_by") in ("gate", "llm")})
    per_cat = {}
    for g, c in cats.items():
        judged = c["pass"] + c["fail_shown"] + c["fail_withheld"] + c["fail_incomplete"]
        per_cat[g] = {"questions": c["questions"], "run_incomplete": c["run_incomplete"], "excluded": c["excluded"], "judged": judged,
                      "pass": rate(c["pass"], judged), "fail_shown": c["fail_shown"], "fail_withheld": c["fail_withheld"], "fail_incomplete": c["fail_incomplete"]}
    tot = Counter()
    for c in cats.values():
        tot.update(c)
    judged = tot["pass"] + tot["fail_shown"] + tot["fail_withheld"] + tot["fail_incomplete"]
    n_abs = len(absent_rows)
    result = {"run": label, "questions": len(questions), "judged": judged, "run_incomplete": tot["run_incomplete"], "excluded": tot["excluded"],
              "overall_pass": rate(tot["pass"], judged), "non_passing_of_all_questions": len(questions) - tot["pass"],
              "non_passing_breakdown": {"fail_shown": tot["fail_shown"], "fail_withheld": tot["fail_withheld"],
                                        "fail_incomplete": tot["fail_incomplete"], "run_incomplete": tot["run_incomplete"], "excluded": tot["excluded"]},
              "failure_reasons": dict(reasons), "per_category": per_cat,
              "refusal_verified_absent": {"questions_run": n_abs,
                                          "gate_only_stopped_before_any_model_call": rate(sum(1 for a in absent_rows if a["gate"]), n_abs),
                                          "refused_end_to_end_gate_or_model": rate(sum(1 for a in absent_rows if a["refused"]), n_abs)},
              "stop_condition_checks": stop,
              "basis": "one reader (Claude); answers marked 'read by hand' in the verdict file were read, others passed on the mechanical triage rule"}
    Path(scores_out).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    L = [f"# Failures in full: {label}", "", "Every answer that did not pass, with its verdict, the draft for a withheld one, and the chunks it cited. "
         "One reader; a verdict is a judgement. Run-incomplete answers (provider errors) are listed at the end, not scored.", ""]
    for q in questions:
        v = verdicts[q["id"]]
        if v["verdict"] in ("pass", "run_incomplete", "excluded"):
            continue
        r = outputs.get(q["id"], {})
        L += [f"## {q['id']} ({q['group']}): {v['verdict']} / {v['reason_class']}", "", f"**Question:** {q['question']}", "",
              f"**Expected:** {q.get('expected_value') or q.get('real_fact') or q.get('expected_facts') or q.get('factors') or q.get('expected_behaviour', '')[:200]}",
              "", f"**Verdict reason:** {v['reason']} *({v['basis']})*", "", "**Answer as the reader received it:**", "", "```", (r.get("answer") or "").strip(), "```", ""]
        if r.get("withheld_draft"):
            L += ["**Withheld draft (not shown to the reader):**", "", "```", r["withheld_draft"].strip(), "```", ""]
        L += ["**Cited chunks:**", ""]
        for c in r.get("cited_chunks") or []:
            L += [f"- [{c.get('number')}] *{c.get('title')} / {c.get('section')}*: {c['text'].strip()[:900]}", ""]
    L += ["## Run incomplete (provider errors; never scored as passes)", ""] + [f"- {i}" for i, v in verdicts.items() if v["verdict"] == "run_incomplete"]
    Path(failures_out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("run", "questions", "judged", "run_incomplete", "excluded", "overall_pass", "non_passing_of_all_questions",
                                             "failure_reasons", "refusal_verified_absent")}, indent=1))
    print("STOP checks:", {k: v for k, v in stop.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
