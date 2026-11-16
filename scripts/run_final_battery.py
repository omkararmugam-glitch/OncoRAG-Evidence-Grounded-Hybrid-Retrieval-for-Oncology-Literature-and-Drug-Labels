"""
Run the frozen v1.0 battery through the system AS SHIPPED.

Not a measurement mode. Verification, regenerate-once and withholding are all
at their defaults and the correction loop is off, because the question the
sign-off asks is what a reader of v1.0 receives - including a withheld answer
when that is what they would get. Any environment override of those settings
aborts the run.

One JSON file per question in evaluation/results/final_battery_outputs/, each
holding everything needed to judge the answer without re-running anything:

  the full answer, untruncated          the exact text of every cited chunk
  the verifier's outcome and findings   the refusal path: gate | model | none
  disclaimers present, and added        latency, by stage
  the retrieval trace: every retrieved chunk with its rank and scores, the
  tiers selected and rejected, and the gate score

RESUMABLE. A question with a saved file is skipped, so a run stopped by the
free tier's daily allowance continues the next day. A generation that failed
on quota is never saved as an answer.

`--consistency` runs the battery's five fixed questions five times each and
saves each run separately.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# The shipped defaults, asserted rather than assumed. A stray variable left
# over from a measurement script would silently turn this into a different
# system from the one being signed off.
for _name in ("VERIFY_ANSWERS", "VERIFY_REGENERATE_ONCE",
              "VERIFY_WITHHOLD_ON_FAILURE", "SELF_CORRECTION"):
    if _name in os.environ:
        raise SystemExit(f"{_name} is set in the environment; the battery runs "
                         "the shipped defaults. Unset it and re-run.")

from src.config import CONFIG  # noqa: E402
from src.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

EVALUATION = CONFIG.project_root / "evaluation"
RESULTS = EVALUATION / "results"
OUTPUTS = RESULTS / "final_battery_outputs"


def quota_failure(answer) -> str | None:
    """'daily', 'minute' or None, from a generation that did not happen."""
    text = " ".join(str(getattr(answer, name, "") or "") for name in ("error",))
    if "PerDay" in text or "per day" in text.lower():
        return "daily"
    if "RESOURCE_EXHAUSTED" in text or "429" in text or "rate limit" in text.lower():
        return "minute"
    return None


def record(question: dict, answer, elapsed: float) -> dict:
    from src.pipeline import TIER_DISCLAIMERS, context_tiers

    blocks = list(answer.context.blocks) if answer.context else []
    cited_numbers = sorted(
        {c.number for c in (answer.citations.cited if answer.citations else [])})
    if not cited_numbers:
        import re
        cited_numbers = sorted({int(n) for n in re.findall(
            r"\[(\d+)\]", answer.answer or "")} & {b.number for b in blocks})
    tiers = list(context_tiers(answer.context)) if answer.context else []
    required = list(dict.fromkeys(
        TIER_DISCLAIMERS[t] for t in tiers if t in TIER_DISCLAIMERS))
    text = answer.answer or ""
    refusal_path = ("gate" if answer.refused_by == "gate"
                    else "model" if answer.refused else "none")

    return {
        "id": question["id"],
        "group": question["group"],
        "question": question["question"],
        "expected_behaviour": question.get("expected_behaviour", ""),
        "ground_truth": {k: question[k] for k in (
            "expected_value", "ground_truth_sentence", "document", "real_fact",
            "fabricated_fact", "false_premise", "near_to", "factors",
            "expected_facts", "expected_tier") if k in question},
        "answer": text,
        "generated": bool(answer.generated),
        "error": answer.error,
        "refusal_path": refusal_path,
        "refused_by": answer.refused_by,
        "gate_score": answer.gate_score,
        "verification_outcome": answer.verification_outcome,
        "verification": answer.verification,
        "withheld_draft": answer.withheld_answer,
        "factor_coverage": answer.factor_coverage,
        "disclaimers": {
            "required_for_context_tiers": required,
            "added_by_code": list(answer.disclaimers_added or []),
            "occurrences": {line: text.count(line) for line in required},
        },
        "citations": {
            "cited_block_numbers": cited_numbers,
            "is_clean": (answer.citations.is_clean if answer.citations else None),
        },
        "cited_chunks": [
            {"number": b.number, "chunk_id": b.chunk_id, "title": b.title,
             "section": b.section, "source_tier": b.source_tier, "text": b.text}
            for b in blocks if b.number in cited_numbers
        ],
        "context_blocks": [
            {"number": b.number, "chunk_id": b.chunk_id, "title": b.title,
             "section": b.section, "source_tier": b.source_tier, "text": b.text}
            for b in blocks
        ],
        "retrieval_trace": {
            "retrieved": [
                {"rank": rank, "chunk_id": item.chunk.chunk_id,
                 "source_tier": item.chunk.source_tier,
                 "title": item.chunk.title, "section": item.chunk.section,
                 "method": item.method, "score": item.score,
                 "rerank_score": item.rerank_score}
                for rank, item in enumerate(answer.retrieved or [], 1)
            ],
            "sections_included": list(answer.sections_included or []),
            "tier_scores": dict(answer.tier_scores or {}),
            "rejected_tiers": dict(answer.rejected_tiers or {}),
            "gate_score": answer.gate_score,
        },
        "latency": {
            "total_s": round(elapsed, 2),
            "stages_ms": {k: round(v, 1) for k, v in (answer.timings or {}).items()},
        },
        "provider": answer.provider,
        "model": answer.model,
        "index_version": getattr(answer, "index_version", None),
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--battery", default=str(EVALUATION / "final_battery.json"))
    parser.add_argument("--delay", type=float, default=7.0,
                        help="seconds between generated answers (free tier)")
    parser.add_argument("--consistency", action="store_true",
                        help="run the five fixed questions five times each")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default=str(OUTPUTS),
                        help="directory for the per-question answers (v1.2 uses its own)")
    args = parser.parse_args()
    outputs = Path(args.out)

    battery = json.loads(Path(args.battery).read_text(encoding="utf-8"))
    by_id = {q["id"]: q for q in battery["questions"]}
    if args.consistency:
        runs = battery["consistency_check"]["runs"]
        jobs = [(by_id[i], f"{i}__run{n}") for i in
                battery["consistency_check"]["questions"] for n in range(1, runs + 1)]
        out_dir = outputs / "consistency"
    else:
        jobs = [(q, q["id"]) for q in battery["questions"]]
        out_dir = outputs
    if args.limit:
        jobs = jobs[: args.limit]
    out_dir.mkdir(parents=True, exist_ok=True)

    todo = [(q, name) for q, name in jobs if not (out_dir / f"{name}.json").exists()]
    print(f"{len(jobs)} runs, {len(jobs) - len(todo)} already saved, "
          f"{len(todo)} to do", flush=True)
    if not todo:
        return 0

    from src.pipeline import RAGPipeline

    assert CONFIG.verify_answers and CONFIG.verify_regenerate_once
    assert CONFIG.verify_withhold_on_failure and not CONFIG.self_correction
    pipeline = RAGPipeline()
    pipeline.warm_up()

    done = 0
    for question, name in todo:
        attempts = 0
        while True:
            attempts += 1
            started = time.perf_counter()
            answer = pipeline.answer(question["question"])
            elapsed = time.perf_counter() - started
            failure = quota_failure(answer)
            if failure == "minute" and attempts < 2:
                # Retry ONCE after a pause, as the task specifies.
                print(f"  {name}: rate limited; waiting 70s and retrying once",
                      flush=True)
                time.sleep(70)
                continue
            break
        if failure == "daily":
            print(f"STOPPED at {name}: the daily request allowance is "
                  f"exhausted. {done} saved this run. Re-run to resume.",
                  flush=True)
            return 2
        if failure == "minute":
            print(f"  {name}: still rate limited after one retry; left for the "
                  "next run", flush=True)
            time.sleep(60)
            continue

        row = record(question, answer, elapsed)
        version = getattr(pipeline, "index_version", None)
        row["index_version"] = version() if callable(version) else version
        (out_dir / f"{name}.json").write_text(
            json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
        done += 1
        print(f"  [{done}/{len(todo)}] {name:20s} {question['group']:24s} "
              f"refusal={row['refusal_path']:5s} "
              f"verify={row['verification_outcome']:10s} "
              f"{row['latency']['total_s']:6.1f}s", flush=True)
        if answer.generated or row["verification_outcome"] == "withheld":
            time.sleep(args.delay)

    remaining = [name for _, name in jobs if not (out_dir / f"{name}.json").exists()]
    if remaining:
        print(f"INCOMPLETE: {len(remaining)} runs not saved: "
              f"{', '.join(remaining[:8])}", flush=True)
        return 1
    print("complete", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
