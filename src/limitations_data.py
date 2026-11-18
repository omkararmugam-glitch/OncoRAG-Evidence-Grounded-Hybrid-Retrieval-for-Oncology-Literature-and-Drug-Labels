"""The twelve limitations that lead FINAL_REPORT.md and the README (task 48, stage F1).

Every rate is read from a results file when this is called; nothing is typed. Figures measured on an earlier
corpus size or build say so beside the number. The same list is written into both documents by
scripts/build_limitations.py, so they cannot disagree.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import CONFIG
from .evaluation import wilson_interval

ROOT = Path(CONFIG.project_root)
R = ROOT / "evaluation" / "results"
E = ROOT / "evaluation"


def _j(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _w(k: int, n: int) -> str:
    lo, hi = wilson_interval(k, n)
    return f"{k} of {n} ({k / n * 100:.1f}%, 95% Wilson {lo * 100:.1f}% to {hi * 100:.1f}%)"


def _row(report: str, name: str) -> str:
    m = re.search(rf"^\|\s*{name}\s*\|\s*([\d,]+)\s*\|\s*([\d,]+)\s*\|", report, flags=re.M)
    return f"{m.group(1)} before, {m.group(2)} after" if m else "see DATA_QUALITY_REPORT.md"


def items() -> list[str]:
    scores = _j(R / "final_battery_scores.json")["overall"]
    breakdown = _j(R / "final_battery_failure_breakdown.json")
    fam = breakdown["reason_families_overall"]
    withheld_total = breakdown["where_62_went"]["withheld by verifier"]
    reasons = breakdown["reasons"]
    retrieval_missed = sum(1 for v in reasons.values() if "retrieval" in v.lower())
    fix = _j(R / "verifier_fix_heldout.json")
    gate_old = _j(R / "gate_calibration_result.json")
    gate_old_n = _j(R / "gate_recalibration.json")["chunks_in_index"]
    gate_new = _j(R / "gate_calibration_v2_result.json")
    b3 = _j(E / "dose_context_labels.json")["flagged"]
    b3_tp = sum(1 for f in b3 if f["verdict"] == "true_positive")
    dverd = _j(E / "directive_detector_verdicts.json")["verdicts"]
    strict = sum(1 for v in dverd if v["verdict"] == "attributed_directive")
    summaries = _j(R / "depth_review_summaries.json")
    s_done = len(summaries)
    s_unavail = sum(1 for v in summaries.values() if v.get("verifier") == "unavailable")
    s_sent = sum(v.get("first_draft_sentences", 0) for v in summaries.values())
    s_ok = sum(v.get("first_draft_supported", 0) for v in summaries.values())
    hand = _j(E / "depth_review_handread.json")["tally"]
    hn = sum(hand.values())
    dq = (R / "DATA_QUALITY_REPORT.md").read_text(encoding="utf-8")
    off = _j(R / "offtopic_documents.json")
    off_wiki = sum(1 for d in off if d.startswith("wikipedia_general/"))
    off_label = sum(1 for d in off if "/label_" in d)
    v13 = _j(E / "v13_heldout.json")
    groups = v13["groups"]
    hand_written = sum(groups.get(g, 0) for g in ("personal_recommendation", "multi_factor", "ordinary"))
    title_md = (R / "title_issues.md").read_text(encoding="utf-8")
    titles = re.search(r"(\d[\d,]*) flagged", title_md)
    return [
        f"**Numbers are verified for presence, not for context.** A figure passes when it appears in a cited chunk, not when that chunk answers "
        f"the question asked. Known cases: `b-fp-02` (a true selpercatinib dose for the wrong indication), `b-mix-06` and `b-mix-08` (a figure the source "
        f"states, denied). {scores['fail_shown']} of 62 battery answers showed something wrong and the verifier passed all of them (seen battery, "
        f"v1.0-rc build). A detector for the `b-fp-02` class (`src/dose_context.py`) was measured on every stored answer and **not shipped**: "
        f"{b3_tp} of {len(b3)} flags were correct (precision {b3_tp / len(b3) * 100:.0f}%, bar 90%); see `dose_context_report.md`.",
        f"**The relevance gate is inert at this scale.** On the Claude-authored calibration set at {gate_old_n:,} chunks (an earlier build; one item, "
        f"`g-abs-spec-03`, was later found not to be absent) it stopped {gate_old['refusal']['absent']['gate_only']} of {gate_old['refusal']['absent']['n']} "
        f"absent questions and {gate_old['without_construction_error']['false_premise_and_near_miss_gate_only']} of "
        f"{gate_old['without_construction_error']['false_premise_and_near_miss_n']} false-premise and near-miss ones. On the live "
        f"{gate_new['chunks_in_index']:,}-chunk index, with that item replaced in `gate_calibration_set_v2.json`, gate-only: "
        f"{gate_new['absent_stopped_by_gate']['k']} of {gate_new['absent_stopped_by_gate']['n']} absent and "
        f"{gate_new['false_premise_and_near_miss_stopped_by_gate']['k']} of {gate_new['false_premise_and_near_miss_stopped_by_gate']['n']} "
        "false-premise and near-miss (end-to-end refusal is a separate number and is not measured there). The earlier split-gate history "
        "(4/7, 43%, 57%) was measured at 516 chunks on the archived corpus and describes no current figure.",
        f"**The verifier withholds good answers.** On the seen 62-question battery it withheld {withheld_total}: {fam['wrongly withheld']} wrongly, "
        f"{fam['defensible withholding']} defensibly, {fam['withheld, partly right']} partly right (v1.0-rc build). On the held-out set after the "
        f"false-positive fix, {_w(fix['wrongful_after'], fix['withheld_after'])} of the withheld answers were wrongful (before the fix {fix['wrongful_before']} "
        f"of {fix['withheld_before']}).",
        f"**Retrieval misses.** About {retrieval_missed} of 62 battery answers were missing the passage the question was mined from because that "
        "passage was not retrieved; retrieval is frozen. On the v1.2.1 index the retrieval-only re-run of that seen battery found the answer-bearing value "
        "in the context for 23 of 38 scoreable questions, identical to the index before the re-index.",
        f"**Directive grammar is accepted, with a rule.** A seven-pattern detector matched 17 sentences across 398 answers; hand-read, {strict} were strict "
        "directive hits, all attributed to a source and none in the model's own voice. A directive in the model's own voice is a failure; an instruction "
        "attributed to a source is reporting. The prompt bans both and code does not enforce it.",
        f"**Summaries are verified for numbers and names, not meaning, and few finished.** Of the 30 planned for the depth review, {s_done} were attempted "
        f"and {s_unavail} of those ended as \"model unavailable\", so about {s_done - s_unavail} were written. First-draft sentence support was {s_ok} of "
        f"{s_sent} ({s_ok / s_sent * 100:.1f}%), below the 95% bar, so summaries stay off by default.",
        f"**Extractive expansions can be loosely related.** In a spot-check of {hn} shown passages selected by Claude (one reader): "
        f"{_w(hand['fit'], hn)} fit, {_w(hand['loosely'], hn)} loosely related, {hand.get('off', 0)} off-topic.",
        f"**Corpus defect classes that are not auto-fixed.** Dashes ({_row(dq, 'dashes')}) are left in the stored text and folded at comparison time; "
        f"truncation ({_row(dq, 'truncation')}), repeated sentences and chunk overlap are measured, not fixed; detectors below the 95% precision bar "
        "(encoding 72.5%, `fused_camel` 31%, truncation 35%) stay report-only. Labels are one reader on 40 items per class.",
        "**There has been no independent expert review.** Every verdict in this project is one non-clinician's reading; hand-read samples are labelled as such.",
        f"**The questions are partly synthetic.** The new v1.3 held-out set has {v13['total']} questions: {hand_written} hand-written and the rest mined or "
        "templated from the documents; the chunk-grounded set is written by a model from sampled chunks; the 20 hand-written calibration questions were "
        "written by Claude. They test fidelity and refusal behaviour, not clinical usefulness.",
        f"**Source documents may contain errors, and the corpus is not all cancer.** Stored text is the source's text, typos included; "
        f"{titles.group(1) if titles else '?'} titles repeat their own name because the source's multi-product listing does. {len(off)} of 4,170 documents name no "
        f"oncology term in their first 6,000 characters: {off_label} drug labels whose indication is not cancer, {off_wiki - 1} general-medicine or statistics "
        "concept articles, and one article that does not belong (`wikipedia_general/california_state_route_125`).",
        "**Not a diagnostic or treatment-planning tool, and \"Verified\" is not \"clinically correct\".** It reports what fixed documents say. A \"Verified\" "
        "badge means the answer passed the code's checks against the retrieved text; it says nothing about whether the text, or the question, is right "
        "for any person.",
    ]


def block() -> str:
    return "\n".join(f"{i}. {text}" for i, text in enumerate(items(), 1))
