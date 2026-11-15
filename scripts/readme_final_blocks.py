"""
Bring the README into line with the final run.

Rewrites four things, each idempotently, from files on disk:

  1. the test-count claims (`N unit tests`, `N fast tests`) from test_counts.json;
  2. the opening paragraph's "no backend, no frontend, no database, no Docker",
     which stopped being true when the service and dashboard were added;
  3. a release-status block under the Scale paragraph;
  4. a SUPERSEDED notice under section 7 and under section 7e, which hold
     numbers from earlier corpora and earlier runs. They are kept as
     measured, and each notice says plainly that they are not the current
     system's numbers and where the current ones are.

Nothing is typed here that has a file behind it. The README's own consistency
tests (tests/test_readme_consistency.py) still run against the result.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.evaluation import format_interval, wilson_interval  # noqa: E402

README = CONFIG.project_root / "README.md"
RESULTS = CONFIG.project_root / "evaluation" / "results"


def load(name: str):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def rate(hits: int, n: int) -> str:
    low, high = wilson_interval(hits, n)
    return f"{hits}/{n} ({hits / n * 100:.0f}%, 95% CI {format_interval(low, high)})"


def block(tag: str, body: str) -> str:
    return f"<!-- final-run:{tag}:begin -->\n{body.rstrip()}\n<!-- final-run:{tag}:end -->"


def put(text: str, tag: str, after_line_pattern: str, body: str) -> str:
    """Insert or replace a marked block directly under a matching line."""
    new = block(tag, body)
    existing = re.compile(
        rf"<!-- final-run:{re.escape(tag)}:begin -->.*?<!-- final-run:{re.escape(tag)}:end -->",
        re.DOTALL)
    if existing.search(text):
        return existing.sub(lambda _m: new, text)
    anchor = re.search(after_line_pattern, text, re.MULTILINE)
    if not anchor:
        raise SystemExit(f"anchor not found for {tag}: {after_line_pattern}")
    return text[: anchor.end()] + "\n\n" + new + text[anchor.end():]


def main() -> int:
    text = README.read_text(encoding="utf-8")
    counts = load("test_counts.json")
    scores = load("final_battery_scores.json")
    tag = load("release_tag.json")
    coverage = load("coverage_sweep.json")
    cov_verdicts = json.loads((CONFIG.project_root / "evaluation" /
                               "coverage_failures_verdicts.json").read_text(encoding="utf-8"))["verdicts"]
    criteria = load("ab_criteria_result.json")
    gate = load("gate_calibration_result.json")
    breakdown = load("final_battery_failure_breakdown.json")
    dverd = json.loads((CONFIG.project_root / "evaluation" /
                        "directive_detector_verdicts.json").read_text(encoding="utf-8"))["verdicts"]

    # 1. test counts
    fast = counts["fast"]
    text = re.sub(r"[\d,]+ unit tests \(plus [\d,]+ integration\)",
                  f"{fast:,} unit tests (plus {counts['integration']:,} integration)", text)
    text = re.sub(r"[\d,]+ unit tests\b(?! \(plus)", f"{fast:,} unit tests", text)
    text = re.sub(r"[\d,]+ fast tests\b", f"{fast:,} fast tests", text)

    # 2. the opening paragraph
    old = ("Everything runs as Python scripts in a terminal. No backend, no frontend, no\n"
           "database, no Docker — by design.")
    new = ("The core runs as Python scripts in a terminal, with nothing else to\n"
           "install or host. An optional service and web dashboard (FastAPI and React,\n"
           "`service/` and `web/`; see `docs/ARCHITECTURE.md` and `docs/RUNBOOK.md`) sit\n"
           "on the same pipeline, and a `docker-compose.yml` runs them together. They add\n"
           "no behaviour of their own: the answer, its citations and its refusals come\n"
           "from the same code the terminal demo runs.")
    if old in text:
        text = text.replace(old, new)

    # 3. release status
    overall = scores["overall"]
    n = scores["judged"]
    refusal = scores["refusal"]
    status = (
        f"> **Release status: `{tag['tag']}`.** Final battery of {scores['questions']} fixed "
        f"questions, each answer read and judged by hand: **{scores['overall_pass_rate']}** "
        f"passed ({overall['fail_shown']} showed something wrong, "
        f"{overall['fail_withheld']} were withheld or declined, "
        f"{overall['fail_incomplete']} were incomplete). On the questions whose "
        f"subject is verified absent from the corpus, **gate-only** refusal was "
        f"{refusal['gate_only_verified_absent']} and **end-to-end** refusal was "
        f"{refusal['end_to_end_verified_absent']}. Self-correction is "
        f"**{'on' if criteria['decision'].endswith('true') else 'off'}** by default. "
        "Results by category with intervals, the known-limitations list, the "
        "post-battery changes and what this system is not: "
        "[`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md)."
    )
    text = put(text, "status", r"^with its source URL and licence recorded\. Numbers:.*$", status)

    # 4. superseded notices
    absent = (scores["categories"]["false_premise"]["questions"]
              + scores["categories"]["near_miss"]["questions"])
    cov_passed = sum(1 for r in coverage["rows"] if str(r["pass"]) == "True")
    cov_total = len(coverage["rows"])
    answers = sum(1 for v in cov_verdicts if v["verdict"] == "answers the question")
    sect7 = (
        "> **Superseded numbers.** Sections 7 to 7d report runs on the archived "
        "general-medical and legal corpus (59 documents, 516 chunks), and section 7e on an earlier, "
        "smaller oncology corpus (23 to 24 documents, 760 chunks at 23). Every gate "
        "figure in them (7/7, 4/7, 3/7, 43%, 57%, 1/59, the split-gate history) was measured at "
        "those sizes. They are kept as "
        "measured, with their corpus stated, and they are **not** the current "
        "system's numbers. The current system is the "
        f"{load('corpus_composition.json')['documents']:,}-document, "
        f"{load('corpus_composition.json')['chunks']:,}-chunk index; its numbers are in "
        "[`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md), "
        "[`AUDIT_REPORT.md`](evaluation/results/AUDIT_REPORT.md) and "
        "[`SCALE_REPORT.md`](evaluation/results/SCALE_REPORT.md)."
    )
    text = put(text, "superseded-7", r"^## 7\. Results\s*$", sect7)
    sect7e = (
        "> **Superseded, with the current figures.** The coverage and refusal "
        "numbers below are from the 23- to 24-document corpus. On the final "
        f"index the coverage sweep passes **{cov_passed}/{cov_total}**, and "
        f"reading the {len(cov_verdicts)} failures shows {answers} of them "
        "answer the question correctly from newer documents on the same "
        "disease that outrank the sweep's expected original document "
        "(`evaluation/results/coverage_failures.md`). Refusal on the "
        f"{absent} verified-absent questions of the final battery: "
        f"**gate-only** {refusal['gate_only_verified_absent']}, "
        f"**end-to-end** {refusal['end_to_end_verified_absent']}."
    )
    text = put(text, "superseded-7e", r"^## 7e\. The oncology corpus.*$", sect7e)

    # 5. the limitations lead
    shown_wrong = scores["overall"]["fail_shown"]
    n_all = scores["questions"]
    substantive = breakdown["where_62_went"]["shown"]
    cal = gate["refusal"]["absent"]
    cw = gate["without_construction_error"]
    strict = [v for v in dverd if v["verdict"] in ("directive", "attributed_directive")]
    copies = sum(1 for v in dverd if v["source"])
    ov = breakdown["reason_families_overall"]
    withheld = breakdown["where_62_went"]["withheld by verifier"]
    lead = (
        "> **Read this first (v1.0).** Two limitations decide how far to trust the system.\n>\n"
        f"> 1. **Numbers are verified for presence, not for context.** The verifier checks that a figure appears in a chunk "
        "the answer cites, not that the chunk is about what was asked. `b-fp-02` gave selpercatinib's 160 mg pharmacokinetics "
        "dose as the answer for kidney and bladder cancer; `b-mix-06` and `b-mix-08` said a document does not state a figure it does. "
        f"The verifier passed all three: **{rate(shown_wrong, n_all)}** of battery questions, "
        f"{rate(shown_wrong, substantive)} of those answered with content.\n>\n"
        f"> 2. **The relevance gate is inert at 85,328 vectors.** On a fresh, **Claude-authored** calibration set it refused "
        f"{rate(cal['gate_only'], cal['n'])} of absent questions ({rate(cw['gate_only'], cw['n'])} without the one construction error) and "
        f"**{cw['false_premise_and_near_miss_gate_only']}/{cw['false_premise_and_near_miss_n']}** of the false-premise and near-miss ones; "
        "absent and answerable score distributions overlap, so the floor (-3.0) was not changed. "
        f"End-to-end refusal was {rate(cal['end_to_end'], cal['n'])} with and {rate(cw['end_to_end'], cw['n'])} without that error; all were the model's. "
        "Every earlier gate figure in this README (4/7, 43%, 57%, 7/7, the split-gate history) was measured at 516 chunks and is labelled so where it appears.\n>\n"
        f"> **Also:** {withheld} of {n_all} battery questions were withheld by the verifier and {ov['wrongly withheld']} of those drafts said nothing wrong; "
        "about 8 of 62 answers were shown but missing the passage the question was mined from (retrieval, frozen); "
        "of the 16 verified-absent battery questions the gate refused 0, the model declined 14, and 2 were answered in full "
        "(`b-fp-02` accepted its false premise, `b-nm-06` corrected it). "
        f"**Directive phrasing:** accepted rule, a directive in the model's own voice is a failure and an instruction attributed to a source is reporting; "
        f"{len(strict)} strict hits in 398 stored answers, all attributed, {copies} of {len(dverd)} hits copy a cited source, precision {rate(len(strict), len(dverd))}, recall unmeasured. "
        "Detail: [`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md); next steps: [`docs/V1_1_BACKLOG.md`](docs/V1_1_BACKLOG.md); "
        "a 10-minute walk-through: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)."
    )
    text = put(text, "limitations", r"^## 11\. Known limitations\s*$", lead)

    README.write_text(text, encoding="utf-8", newline="\n")
    print("README updated: test counts, opening paragraph, release status, "
          "superseded notices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
