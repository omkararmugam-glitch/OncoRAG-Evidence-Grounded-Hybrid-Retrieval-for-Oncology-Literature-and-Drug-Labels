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
    from src.limitations_data import block as limitations_block

    lead = ("**Read this first (v1.3).** Twelve limitations decide how far to trust the system. Every rate below is read from a results "
            "file; a figure measured on an earlier build or corpus size says so beside the number. Detail: "
            "[`FINAL_REPORT.md`](evaluation/results/FINAL_REPORT.md); next steps: [`docs/V1_1_BACKLOG.md`](docs/V1_1_BACKLOG.md); "
            "a 10-minute walk-through: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

" + limitations_block())
    text = put(text, "limitations", r"^## 11\. Known limitations\s*$", lead)

    README.write_text(text, encoding="utf-8", newline="\n")
    print("README updated: test counts, opening paragraph, release status, "
          "superseded notices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
