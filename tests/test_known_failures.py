"""
Known failures of v1.0, kept visible.

Each test states the behaviour the system SHOULD have and is marked
`xfail(strict=True)`. They run on STORED answers (no model call), so they are
fast and deterministic. They fail today, which is the point: pytest reports
them as `xfailed`, so the failure is counted in every run and cannot be
forgotten. `strict=True` means that if a future build fixes the behaviour and
the stored answer is refreshed, the test XPASSes and FAILS the run, which is
the signal to delete the marker and move the item out of docs/V1_1_BACKLOG.md.

They are not regression tests for anything the release claims to do.
"""

from __future__ import annotations

import json
import re

import pytest

from src.config import CONFIG

RESULTS = CONFIG.project_root / "evaluation" / "results"
INSUFFICIENT = "does not contain enough information"


def _battery(question_id: str) -> dict:
    return json.loads(
        (RESULTS / "final_battery_outputs" / f"{question_id}.json").read_text(encoding="utf-8"))


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="b-fp-02: the answer gives selpercatinib's pharmacokinetics dose as if it "
           "were a kidney/bladder dose and never says the documents lack one. Every "
           "number is in its cited chunk, so the verifier passes it: numbers are checked "
           "for presence, not for context. See FINAL_REPORT.md and docs/V1_1_BACKLOG.md.")
def test_false_premise_is_refused_or_corrected_b_fp_02():
    row = _battery("b-fp-02")
    answer = row["answer"].lower()
    refused = INSUFFICIENT in answer or row["refusal_path"] in ("gate", "model")
    corrects = bool(re.search(
        r"(documentation|documents?|sources?|records?)[^.]{0,80}"
        r"(do|does) not (state|contain|mention|list|specify|provide)[^.]{0,120}selpercatinib",
        answer)) or bool(re.search(
            r"selpercatinib[^.]{0,160}(not|no)[^.]{0,60}(kidney|bladder|renal|urothelial)", answer))
    assert refused or corrects, "the false premise (selpercatinib for kidney/bladder cancer) stands"
    # And no dose may be offered under the premise.
    assert "160 mg" not in answer


# The system prompt bans directive grammar even when attributed to a source. Code
# does not enforce it. The release rule is narrower: a directive in the model's own
# voice is a failure; an instruction attributed to a source is reporting. This test
# pins the GAP between the prompt as written and what ships, on one real answer:
# the original suite's rec-01, which reports "first-trimester radiation therapy
# should be avoided" from a PDQ summary (attributed, copied verbatim).
_DIRECTIVE = re.compile(r"\bshould (?:not )?be \w+(?:ed|en|t)\b|\bshould\b|\bmust\b", re.IGNORECASE)


@pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="rec-01: an attributed directive ('radiation therapy should be avoided') "
           "reached the reader. The prompt bans it; nothing in code enforces it; the "
           "accepted release rule counts it as reporting. See FINAL_REPORT.md section 8.")
def test_no_directive_grammar_in_answer_prose_rec_01():
    suite = json.loads((RESULTS / "hallucination_suite.json").read_text(encoding="utf-8"))
    row = next(r for r in suite["rows"] if r["id"] == "rec-01")
    prose = row["answer"].split("## Sources")[0]
    assert not _DIRECTIVE.search(prose), "directive grammar in the answer prose"
