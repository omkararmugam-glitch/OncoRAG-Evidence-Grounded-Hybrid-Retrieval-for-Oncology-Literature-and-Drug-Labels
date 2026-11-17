"""diff.* placeholders: the figures behind "what this project does differently" (task 47).

Every value is read from a results file under evaluation/ when it is resolved. Nothing here is a typed
number. A key whose file is missing raises, so a page cannot be built on a result that does not exist yet.

Two self-correction measurements exist and they are NOT the same thing, so they have separate keys:

  sc_design_*    the FIRST A/B, on the 72 answers whose reading produced the verifier's false-positive fix.
                 It ran BEFORE that fix, so it measured the loop repairing mostly false alarms. It is kept
                 for the record and is superseded as a decision (SELF_CORRECTION_REPORT.md).
  sc_heldout_*   the A/B on the held-out set, with the criteria in ab_criteria.md fixed before it ran.

The toggle's help text quotes both, each labelled with what it measured.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import CONFIG

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"
EVALUATION = Path(CONFIG.project_root) / "evaluation"


class EvidenceError(KeyError):
    """A figure's source file is missing or lacks the field."""


def _load(path: Path) -> Any:
    if not path.exists():
        raise EvidenceError(f"{path.relative_to(CONFIG.project_root)} is missing; the figure cannot be resolved")
    return json.loads(path.read_text(encoding="utf-8"))


def _rate(summary: dict, label_prefix: str) -> dict:
    for row in summary["rates"]:
        if row["label"].startswith(label_prefix):
            return row
    raise EvidenceError(f"no rate labelled {label_prefix!r}")


def _pct(row: dict) -> str:
    return f"{row['rate'] * 100:.1f}% ({row['successes']} of {row['n']})"


def _upper(row: dict) -> str:
    return row["ci_95"].strip("[]").split(",")[1].strip()


def sc(key: str) -> tuple[str, Any, str]:
    design_path = RESULTS / "self_correction_ab.json"
    held_path = RESULTS / "self_correction_ab_heldout.json"
    crit_path = RESULTS / "ab_criteria_result.json"
    if key.startswith("design_"):
        s = _load(design_path)["summary"]
        src = "evaluation/results/self_correction_ab.json"
        if key == "design_withheld_before":
            r = _rate(s, "BEFORE: withheld")
            return _pct(r), r["rate"], src
        if key == "design_withheld_after":
            r = _rate(s, "AFTER:  withheld rate (whole")
            return _pct(r), r["rate"], src
        if key == "design_meaning_changed":
            v = _load(EVALUATION / "correction_review_verdicts.json")["verdicts"]
            rows = v if isinstance(v, list) else list(v.values())
            changed = sum(1 for x in rows if x.get("verdict") == "meaning_changed")
            return f"{changed} of {len(rows)} changed answers", changed, "evaluation/correction_review_verdicts.json"
        if key == "design_false_correction":
            r = _rate(s, "false-correction rate")
            return f"{r['successes']} of {r['n']} (95% upper bound {_upper(r)})", r["rate"], src
    if key.startswith("rerun_"):
        s = _load(RESULTS / "self_correction_ab_heldout_rerun.json")["summary"]
        src = "evaluation/results/self_correction_ab_heldout_rerun.json"
        if key == "rerun_withheld_before":
            r = _rate(s, "BEFORE: withheld")
            return _pct(r), r["rate"], src
        if key == "rerun_withheld_after":
            r = _rate(s, "AFTER:  withheld rate (whole")
            return _pct(r), r["rate"], src
        if key == "rerun_changed":
            r = _rate(s, "false-correction rate")
            return f"{r['n']} changed answers", r["n"], src
        if key == "rerun_false_correction":
            r = _rate(s, "false-correction rate")
            return f"{r['successes']} of {r['n']} changed answers (95% upper bound {_upper(r)})", r["rate"], src
    if key.startswith("heldout_"):
        s = _load(held_path)["summary"]
        src = "evaluation/results/self_correction_ab_heldout.json"
        if key == "heldout_withheld_before":
            r = _rate(s, "BEFORE: withheld")
            return _pct(r), r["rate"], src
        if key == "heldout_withheld_after":
            r = _rate(s, "AFTER:  withheld rate (whole")
            return _pct(r), r["rate"], src
        if key == "heldout_partial_after":
            r = _rate(s, "AFTER:  partially")
            return _pct(r), r["rate"], src
        if key == "heldout_false_correction":
            r = _rate(s, "false-correction rate")
            return f"{r['successes']} of {r['n']} changed answers (95% upper bound {_upper(r)})", r["rate"], src
        c = _load(crit_path)
        csrc = "evaluation/results/ab_criteria_result.json"
        if key == "heldout_changed":
            n = c["criterion_b"]["changed_answers"]
            return f"{n} changed answers", n, csrc
        if key == "heldout_needed":
            n = c["criterion_b"]["needed"]
            return f"{n} changed answers", n, csrc
        if key == "heldout_meaning_changed":
            ids = c["criterion_c"]["meaning_changed"]
            return f"{len(ids)} of {c['criterion_b']['changed_answers']} changed answers", len(ids), csrc
        if key == "heldout_criterion_b":
            ok = c["criterion_b"]["evaluable"]
            return ("evaluable" if ok else "could not be evaluated: too few changed answers"), ok, csrc
        if key == "heldout_decision":
            return c["decision"], c["decision"], csrc
    raise EvidenceError(f"diff.sc_{key} is not known")


def resolve(key: str) -> tuple[str, Any, str]:
    """(text, value, source) for one diff.* key."""
    head, _, rest = key.partition("_")
    if head == "sc":
        return sc(rest)
    handler = EXTRA.get(head)
    if handler is not None:
        return handler(rest)
    raise EvidenceError(f"diff.{key} is not known")


def _wilson_text(k: int, n: int) -> str:
    from .evaluation import wilson_interval

    lo, hi = wilson_interval(k, n)
    return f"{k} of {n} ({k / n * 100:.1f}%, 95% interval {lo * 100:.1f}% to {hi * 100:.1f}%)"


def _git_first_commit(path: str) -> str:
    import subprocess

    out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cI", "--", path], cwd=CONFIG.project_root,
                         capture_output=True, text=True).stdout.split()
    if not out:
        raise EvidenceError(f"{path} has no commit in git history")
    return out[-1]


def battery(key: str) -> tuple[str, Any, str]:
    scores = _load(RESULTS / "final_battery_scores.json")
    src = "evaluation/results/final_battery_scores.json"
    if key == "pass":
        o = scores["overall"]
        return f"{scores['overall_pass_rate']} judged by hand by one reader; {o['fail_shown']} showed something wrong", o["pass"], src
    if key == "size":
        return f"{scores['questions']} questions", scores["questions"], src
    if key == "committed":
        a = _git_first_commit("evaluation/final_battery.json")
        b = _git_first_commit("evaluation/results/final_battery_scores.json")
        return f"the question file was first committed {a[:16]}, its scores {b[:16]}", a, "git history of evaluation/final_battery.json"
    raise EvidenceError(f"diff.battery_{key} is not known")


def fusion(key: str) -> tuple[str, Any, str]:
    d = _load(RESULTS / "fusion_and_pool_experiments.json")
    src = "evaluation/results/fusion_and_pool_experiments.json"
    if key == "small":
        rows = {r["alpha"]: r for r in d["convex_alpha_sweep"]}
        v, h = rows[1.0], rows[0.5]
        return (f"on the archived corpus ({d['chunks']} chunks, {d['n_answerable']} questions) vector-only scored Recall@5 {v['recall']:.3f} and "
                f"MRR {v['mrr']:.3f}; the default hybrid scored {h['recall']:.3f} and {h['mrr']:.3f}"), v["recall"], src
    scores = RESULTS / "compare_arms_scores.json"
    c = _load(scores)["arms"]
    csrc = "evaluation/results/compare_arms_scores.json"
    r = {a: c[a]["retrieval"] for a in "ABC"}
    if key == "value_a":
        x = r["A"]["hit_rate_value_in_top5"]
        return _wilson_text(x["k"], x["n"]), x["rate"], csrc
    if key == "value_b":
        x = r["B"]["hit_rate_value_in_top5"]
        return _wilson_text(x["k"], x["n"]), x["rate"], csrc
    if key == "value_c":
        x = r["C"]["hit_rate_value_in_top5"]
        return _wilson_text(x["k"], x["n"]), x["rate"], csrc
    raise EvidenceError(f"diff.fusion_{key} is not known")


def verifier(key: str) -> tuple[str, Any, str]:
    fix = _load(RESULTS / "verifier_fix_heldout.json")
    src = "evaluation/results/verifier_fix_heldout.json"
    if key == "heldout":
        return (f"on {fix['prose_answers']} held-out prose answers it withheld {fix['withheld_after']} (down from {fix['withheld_before']} "
                f"before its false-positive fix), and {fix['wrongful_after']} of those {fix['withheld_after']} were hand-labelled wrongful"), fix["wrongful_after"], src
    if key == "battery":
        b = _load(RESULTS / "final_battery_failure_breakdown.json")["where_62_went"]
        s = _load(RESULTS / "final_battery_scores.json")["overall"]
        return (f"on the 62-question battery it withheld {b['withheld by verifier']} drafts and passed {s['fail_shown']} answers that showed "
                "something wrong"), b["withheld by verifier"], "evaluation/results/final_battery_failure_breakdown.json"
    raise EvidenceError(f"diff.verifier_{key} is not known")


def gate(key: str) -> tuple[str, Any, str]:
    g = _load(RESULTS / "gate_calibration_result.json")
    re_ = _load(RESULTS / "gate_recalibration.json")
    src = "evaluation/results/gate_calibration_result.json"
    absent, wo = g["refusal"]["absent"], g["without_construction_error"]
    if key == "inert":
        return (f"measured at {re_['chunks_in_index']:,} chunks (before the v1.2.1 re-index): the gate alone refused {absent['gate_only']} of "
                f"{absent['n']} questions whose subject is absent, and {wo['false_premise_and_near_miss_gate_only']} of "
                f"{wo['false_premise_and_near_miss_n']} false-premise and near-miss ones"), absent["gate_only"], src
    if key == "history":
        return "the dated history of the split gate is in evaluation/results/relevance_gate_history.md", None, "evaluation/results/relevance_gate_history.md"
    raise EvidenceError(f"diff.gate_{key} is not known")


def leakage(key: str) -> tuple[str, Any, str]:
    s = _load(RESULTS / "domain_leakage.json")["summary"]
    src = "evaluation/results/domain_leakage.json"
    if key == "rate":
        return (f"on {s['n_questions']} questions ({s['n_single_domain']} single-domain) against the archived medical-and-legal corpus, "
                f"retrieval leakage {s['retrieval_leakage_rate'] * 100:.1f}%, context leakage {s['context_leakage_rate'] * 100:.1f}%, "
                f"citation leakage {s['citation_leakage_rate'] * 100:.1f}%"), s["context_leakage_rate"], src
    raise EvidenceError(f"diff.leakage_{key} is not known")


def lint(key: str) -> tuple[str, Any, str]:
    d = _load(RESULTS / "data_quality.json")
    src = "evaluation/results/data_quality.json"
    w, r = d["words"], d["regression"]
    if key == "words":
        return (f"{w['removed']:,} words removed and {w['inserted']:,} inserted across {w['documents_compared']:,} documents, every inserted "
                "word present in the raw download"), w["removed"], src
    if key == "regression":
        return f"{r['lost']} of {r['previously_retrievable']} previously retrievable questions lost their expected document", r["lost"], src
    raise EvidenceError(f"diff.lint_{key} is not known")


def limits(key: str) -> tuple[str, Any, str]:
    s = _load(RESULTS / "final_battery_scores.json")["overall"]
    if key == "shown_wrong":
        return (f"{s['fail_shown']} of 62 battery answers showed something wrong and the verifier passed them, among them b-fp-02 (a true dose in "
                "the wrong context)"), s["fail_shown"], "evaluation/results/final_battery_scores.json"
    raise EvidenceError(f"diff.limits_{key} is not known")


EXTRA: dict[str, Any] = {"battery": battery, "fusion": fusion, "verifier": verifier, "gate": gate, "leakage": leakage,
                         "lint": lint, "limits": limits}


# Keys the web app shows (the toggle's help text). Built into web/src/reference/evidence.json by
# scripts/build_evidence.py; a test checks that file equals a fresh resolution.
WEB_KEYS = [
    "sc_heldout_withheld_before", "sc_heldout_withheld_after", "sc_heldout_partial_after", "sc_heldout_false_correction",
    "sc_heldout_changed", "sc_heldout_needed", "sc_heldout_meaning_changed", "sc_heldout_criterion_b",
    "sc_rerun_withheld_before", "sc_rerun_withheld_after", "sc_rerun_changed", "sc_rerun_false_correction",
    "sc_design_withheld_before", "sc_design_withheld_after", "sc_design_meaning_changed", "sc_design_false_correction",
]


def web_facts() -> dict[str, str]:
    return {key: resolve(key)[0] for key in WEB_KEYS}
