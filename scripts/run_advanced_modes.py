"""Run every arm over every question of both sets (evaluation/advanced_modes_plan.md). Resumable.

  python scripts/run_advanced_modes.py

Question by question, all arms, so a run cut short is still paired. Records are the battery runner's own, plus the
mode trace. A failed generation is not saved, so a re-run retries it. A daily quota stops the run.
"""

from __future__ import annotations

import copy
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import run_final_battery as rb  # noqa: E402  (asserts the shipped defaults are not overridden)
from rag import orchestrator as orc  # noqa: E402
from rag.orchestrator.llm_cache import CachedProvider  # noqa: E402
from rag.orchestrator.numpy_index import load_retriever  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402

ARMS = ("classic", "adaptive", "corrective", "reflective", "full", "agentic")
SETS = {"heldout": "v13_heldout.json", "battery": "final_battery.json"}
OUT = ROOT / "evaluation" / "results" / "advanced_modes"


def one(pipeline, question: str, arm: str):
    """(answer, trace, provider used) for one question in one arm."""
    if arm == "classic":
        clone = copy.copy(pipeline)
        clone.provider = CachedProvider(pipeline.provider)          # so arms that send the same input are paired
        return orc.run(clone, question, "classic")[0], None, clone.provider
    seen: list[CachedProvider] = []
    original = orc.CachedProvider

    def keep(*args, **kwargs):
        seen.append(original(*args, **kwargs))
        return seen[-1]

    orc.CachedProvider = keep
    try:
        answer, trace = orc.run(pipeline, question, arm)
    finally:
        orc.CachedProvider = original
    return answer, trace, seen[0]


def main() -> int:
    pipeline = RAGPipeline(retriever=load_retriever())
    pipeline.warm_up()
    sets = {name: json.loads((ROOT / "evaluation" / file).read_text(encoding="utf-8"))["questions"] for name, file in SETS.items()}
    failures_in_a_row = 0
    for name, questions in sets.items():                            # held-out first: it is the test
        for number, q in enumerate(questions, 1):
            for arm in ARMS:
                path = OUT / name / arm / f"{q['id']}.json"
                if path.exists():
                    continue
                for attempt in (1, 2):
                    started = time.perf_counter()
                    answer, trace, provider = one(pipeline, q["question"], arm)
                    elapsed = time.perf_counter() - started
                    failed = not answer.generated and not answer.refused and answer.verification_outcome != "withheld"
                    quota = rb.quota_failure(answer) if failed else None
                    if not failed or quota == "daily" or attempt == 2:
                        break
                    time.sleep(70 if quota == "minute" else 30)
                if quota == "daily":
                    print("STOP: daily quota reached; re-run to resume.", flush=True)
                    return 2
                if failed:
                    failures_in_a_row += 1
                    print(f"{q['id']} {arm}: generation failed ({str(answer.error)[:70]})", flush=True)
                    if failures_in_a_row >= 12:
                        print("STOP: 12 failures in a row; the provider is down. Re-run to resume.", flush=True)
                        return 2
                    continue
                failures_in_a_row = 0
                row = rb.record({"id": q["id"], "group": q["group"], "question": q["question"]}, answer, elapsed)
                row["orchestrator"] = trace
                row["llm_calls"], row["llm_calls_from_cache"] = provider.calls, provider.cache_hits
                row["latency_s"] = round(elapsed - provider.waited_seconds + provider.model_seconds, 2)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(row, indent=1, ensure_ascii=False), encoding="utf-8")
                if provider.calls > provider.cache_hits:
                    time.sleep(4)
            print(f"[{name} {number}/{len(questions)}] {q['id']}", flush=True)
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
