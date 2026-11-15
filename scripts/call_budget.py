"""
Projected model calls against the free tier's daily limit, from the battery's
own records.

A generated answer costs ONE call; a draft the verifier rejects costs a SECOND
(regenerate-once), whether the second draft then passes ('regenerated') or the
answer is withheld. A gate refusal costs none. The correction loop is off, so
it adds nothing. The limit is the one this project's own 429 responses name:
500 requests per day per model on the free tier.

This is a projection from one question set. It depends on how many drafts the
verifier rejects, which varies by question; the battery was built to provoke
failures, so an ordinary mix would cost less.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
DAILY_LIMIT = 500


def calls_for(row: dict) -> int:
    if row["refusal_path"] == "gate":
        return 0
    if not row["generated"] and row["verification_outcome"] != "withheld":
        return 0           # provider error: counted separately, not a design cost
    return 2 if row["verification_outcome"] in ("regenerated", "withheld") else 1


def main() -> int:
    rows = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((RESULTS / "final_battery_outputs").glob("*.json"))]
    consistency = [json.loads(p.read_text(encoding="utf-8"))
                   for p in sorted((RESULTS / "final_battery_outputs" / "consistency").glob("*.json"))]
    out = {}
    for name, data in (("battery", rows), ("consistency", consistency),
                       ("all", rows + consistency)):
        calls = sum(calls_for(r) for r in data)
        generating = sum(1 for r in data if r["refusal_path"] != "gate")
        out[name] = {
            "questions": len(data), "model_calls": calls,
            "calls_per_question": round(calls / len(data), 3),
            "gate_refused_no_call": len(data) - generating,
            "second_draft_calls": sum(1 for r in data if r["verification_outcome"]
                                      in ("regenerated", "withheld")),
        }
    per = out["all"]["calls_per_question"]
    out["projection"] = {
        "daily_limit": DAILY_LIMIT,
        "calls_per_question": per,
        "questions_per_day_default": int(DAILY_LIMIT / per),
        "questions_per_day_no_regeneration": int(DAILY_LIMIT / (
            out["all"]["model_calls"] - out["all"]["second_draft_calls"]) * len(rows + consistency)),
        "the_battery_itself": f"{out['battery']['model_calls']} calls for "
                              f"{out['battery']['questions']} questions = "
                              f"{out['battery']['model_calls'] / DAILY_LIMIT:.0%} of one day",
        "with_consistency_runs": f"{out['all']['model_calls']} calls = "
                                 f"{out['all']['model_calls'] / DAILY_LIMIT:.0%} of one day",
        "note": "Provider 503/429 retries are not counted: they are failures, "
                "not part of the design. The per-minute limit, not the daily "
                "one, was the binding constraint during every run.",
    }
    (RESULTS / "call_budget.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
