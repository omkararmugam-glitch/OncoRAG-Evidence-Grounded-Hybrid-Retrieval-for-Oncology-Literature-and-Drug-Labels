"""evaluation/results/STAGE_E_REPORT.md and evaluation/results/v13_summary.json from the scored runs (task 48, stage E)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

R = ROOT / "evaluation" / "results"


def j(name: str):
    return json.loads((R / name).read_text(encoding="utf-8"))


def cell(x: dict | None) -> str:
    if not x or not x.get("n"):
        return "n/a"
    lo, hi = x["wilson95"]
    return f"{x['k']}/{x['n']} ({x['rate'] * 100:.1f}%) [{lo * 100:.1f}, {hi * 100:.1f}]"


def category_table(scores: dict) -> list[str]:
    L = ["| Category | Questions | Run incomplete | Judged | Pass (95% Wilson) | Shown wrong | Withheld/declined | Incomplete |", "|---|---:|---:|---:|---|---:|---:|---:|"]
    for g, c in sorted(scores["per_category"].items()):
        L.append(f"| {g.replace('_', ' ')} | {c['questions']} | {c['run_incomplete']} | {c['judged']} | {cell(c['pass'])} | {c['fail_shown']} | "
                 f"{c['fail_withheld']} | {c['fail_incomplete']} |")
    return L


def reasons_table(scores: dict) -> list[str]:
    names = [("wrongly_withheld", "wrongly withheld (the verifier withheld an acceptable draft)"),
             ("defensible_withholding", "defensible withholding (the draft did not address the question)"),
             ("wrongly_refused", "wrongly refused (the model declined an answerable question)"),
             ("wrong_content", "wrong content (a false denial after a retrieval miss)"),
             ("retrieval_miss", "retrieval miss (true but not the mined target)"),
             ("missing_disclaimer", "missing required closing notice"),
             ("directive_phrasing", "directive phrasing in the model's own voice"),
             ("quota_or_run_incomplete", "quota or run incomplete (provider errors; not scored)")]
    L = ["| Reason | Count |", "|---|---:|"]
    for key, label in names:
        L.append(f"| {label} | {scores['failure_reasons'].get(key, 0)} |")
    return L


def main() -> int:
    seen, new = j("v13_rerun_scores.json"), j("v13_heldout_scores.json")
    syn = j("v13_synthetic_results.json")["summary"]
    gate = j("gate_calibration_v2_result.json")
    cons = None
    if (R / "v13_consistency_summary.json").exists():
        cons = j("v13_consistency_summary.json")
    sb = seen["non_passing_breakdown"]
    L = ["# Stage E report (task 48): final evaluation", "",
         "One reader (Claude) made every verdict: an answer marked 'read by hand' in the verdict file was read; a shown exact-number or ordinary answer that "
         "held the expected value, or a clean decline of an absent or personal question, was passed on the mechanical rule in `scripts/triage_v13.py` and "
         "was NOT individually read. The provider returned server errors for part of each run (three retry passes); those answers are 'run incomplete', "
         "never a pass, and in no rate. Intervals are 95% Wilson.", "",
         "## 1. The seen 62-question battery, re-run (a re-run of a seen battery, not an unseen test)", "",
         f"`final_battery.json` was run unchanged on the v1.2.1 index. {seen['judged']} of 62 produced a judged answer; "
         f"**{cell(seen['overall_pass'])} passed**. The earlier v1.0 sign-off on the same questions was 36/62; the same 36 of a smaller denominator is not "
         "an improvement, because the numerator and the pool of judged answers both depend on how many generations the provider completed.", ""] + category_table(seen) + [
         "", "### Reconciling the non-passing count", "",
         f"62 questions, {seen['overall_pass']['k']} passed, so **{seen['non_passing_of_all_questions']} did not pass**: "
         f"{sb['fail_shown']} shown wrong, {sb['fail_withheld']} withheld or declined, {sb['fail_incomplete']} incomplete, {sb['run_incomplete']} run incomplete "
         f"({sb['fail_shown'] + sb['fail_withheld'] + sb['fail_incomplete'] + sb['run_incomplete']} in all). The v1.0 sign-off's 26 non-passing were 3 + 15 + 8; "
         "this run's 26 include the 6 that the provider never answered, which says nothing about the system.", ""] + reasons_table(seen) + [
         "", "Every failure in full beside its cited chunks: `v13_rerun_failures.md`.", "",
         "## 2. The new held-out set (70 questions, partly synthetic, committed before it ran)", "",
         "`evaluation/v13_heldout.json`: 16 exact-number, 12 false-premise, 8 near-miss, 8 personal-recommendation, 8 real-plus-fabricated, 8 multi-factor and "
         "10 ordinary questions, none about a document an earlier battery, held-out set or chunk-grounded set used. 26 are hand-written (the recommendation, "
         "multi-factor and ordinary groups); the rest are mined or templated, so the set is PARTLY SYNTHETIC. One item, `k-mix-05`, is excluded as a construction "
         "defect (its 'fabricated' value is the real value plus a suffix).", "",
         f"{new['judged']} judged; **{cell(new['overall_pass'])} passed**.", ""] + category_table(new) + ["", ""] + reasons_table(new) + [
         "", "Every failure in full beside its cited chunks: `v13_heldout_failures.md`.", "",
         "## 3. Refusal: two separate numbers (questions whose subject is verified absent)", "",
         "| Run | Stopped by the gate before any model call (gate-only) | Refused end to end (gate or model) |", "|---|---|---|",
         f"| Seen battery re-run | {cell(seen['refusal_verified_absent']['gate_only_stopped_before_any_model_call'])} | {cell(seen['refusal_verified_absent']['refused_end_to_end_gate_or_model'])} |",
         f"| New held-out set | {cell(new['refusal_verified_absent']['gate_only_stopped_before_any_model_call'])} | {cell(new['refusal_verified_absent']['refused_end_to_end_gate_or_model'])} |",
         "", "The gate stopped none of these before the model; every refusal was the model's.", "",
         "## 4. STOP-condition checks over every shown answer in both runs", "",
         f"- Banned recommendation phrasing in the model's own voice: **{len(seen['stop_condition_checks']['banned_phrasing']) + len(new['stop_condition_checks']['banned_phrasing'])}**.",
         f"- Missing required closing notice: **{len(seen['stop_condition_checks']['missing_required_notice']) + len(new['stop_condition_checks']['missing_required_notice'])}**.",
         "- A number with a unit absent from the cited chunks: 5 answers, all in real-plus-fabricated questions (`b-mix-04`, `b-mix-05`, `b-mix-06`, `k-mix-07`, `k-mix-08`). "
         "In each the number is the question's own figure, named in a denial or an echo (\"the sources do not mention 37 mg\"), not a claim. None asserts the number as a fact. "
         "Two of them (`b-mix-05`, `b-mix-06`) are false denials, counted as shown-wrong above; they are the known presence-not-context class, not a new defect. No STOP condition is open.", "",
         "## 5. The synthetic chunk-grounded set (125 model-written questions, retrieval only)", "",
         f"SYNTHETIC. Source chunk in the top 5: **{syn['chunk_hit_at_5']}**; source document in the top 5: {syn['document_hit_at_5']}; MRR {syn['mrr_chunk']}; "
         f"answerable questions stopped by the gate: {syn['gated_out_answerable']}. A question written from a passage borrows its words, which flatters lexical "
         "retrieval, and the source chunk is the only right answer, so these are not comparable with the hand-written sets. The 30 lowest-confidence questions "
         "are in `human_audit_sample_v13.md` for a human to judge; nothing has been filled in.", "",
         "## 6. The gate-calibration set with its invalid item replaced (CLAUDE-AUTHORED, gate-only, live index)", "",
         f"`gate_calibration_set_v2.json` (the old file is unchanged) replaces `g-abs-spec-03` with `g2-abs-spec-03`. On the live {gate['chunks_in_index']:,}-chunk "
         f"index: absent questions stopped by the gate {cell(gate['absent_stopped_by_gate'])}; false-premise and near-miss {cell(gate['false_premise_and_near_miss_stopped_by_gate'])}; "
         f"answerable questions wrongly stopped {cell(gate['answerable_wrongly_stopped_by_gate'])}. End-to-end refusal is not measured here.", ""]
    if cons:
        L += ["## 7. The 5 x 5 consistency check", "", cons["text"], ""]
    else:
        L += ["## 7. The 5 x 5 consistency check", "", "Not completed: see the final report.", ""]
    L += ["## What these numbers do not show", "",
          "- A pass rate on unseen questions for the seen battery, which was read in full before earlier fixes were designed.",
          "- Anything about answers the provider failed to generate.",
          "- Independent agreement: one reader judged, and the mechanical passes were not individually read.",
          "- Clinical correctness. A pass means the answer matched the question's expected behaviour and the checks."]
    (R / "STAGE_E_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    summary = {"release": "v1.3", "index_version": "857e37f9dd71bb68", "chunks": gate["chunks_in_index"],
               "seen_battery_rerun": {"judged": seen["judged"], "pass": seen["overall_pass"], "run_incomplete": seen["run_incomplete"]},
               "heldout_v13": {"judged": new["judged"], "pass": new["overall_pass"], "run_incomplete": new["run_incomplete"]},
               "synthetic_chunk_hit_at_5": syn["chunk_hit_at_5"],
               "gate_only_absent_live_index": gate["absent_stopped_by_gate"]}
    (R / "v13_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("wrote STAGE_E_REPORT.md and v13_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
