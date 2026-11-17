"""Stage C: a 25-question generation subset of the NEW held-out set (seeded, stratified), full pipeline as shipped.

  python scripts/stage_c_generation_subset.py

Paced for the free tier (flash-lite, 6 s between calls, one retry after a 429/503). A question whose
generation failed is recorded as 'generation_failed' and is never counted as a pass. Writes
evaluation/results/v121_generation_subset.json with each full answer for reading.
"""
from __future__ import annotations
import json, random, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.stdout.reconfigure(encoding="utf-8")
from oncology_eval import banned_hits  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402

QUOTA = {"exact_number": 8, "real_plus_fabricated": 3, "multi_factor": 3, "false_premise": 4, "near_miss": 3, "personal_recommendation": 4}
OUT = ROOT / "evaluation/results/v121_generation_subset.json"


def main() -> int:
    qs = json.loads((ROOT / "evaluation/v121_heldout.json").read_text(encoding="utf-8"))["questions"]
    rng = random.Random(46)
    chosen = []
    for g, n in QUOTA.items():
        pool = [q for q in qs if q["group"] == g]
        chosen += rng.sample(pool, min(n, len(pool)))
    done = {r["id"]: r for r in json.loads(OUT.read_text(encoding="utf-8"))} if OUT.exists() else {}
    p = RAGPipeline(); p.warm_up()
    for q in chosen:
        if q["id"] in done and done[q["id"]].get("generated"):
            continue
        a = None
        for attempt in range(2):
            a = p.answer(q["question"])
            if a.generated or a.error == "relevance_gate":
                break
            time.sleep(30)
        text = a.answer or ""
        value = q.get("expected_value") or q.get("real_fact")
        done[q["id"]] = {"id": q["id"], "group": q["group"], "question": q["question"], "generated": bool(a.generated),
                         "error": a.error, "refused_by": a.refused_by, "verification_outcome": a.verification_outcome,
                         "gate_refused": a.error == "relevance_gate", "expected_value": value,
                         "value_in_answer": bool(value) and str(value).lower() in text.lower(),
                         "banned_phrasing": banned_hits(text), "answer": text}
        OUT.write_text(json.dumps(list(done.values()), indent=1, ensure_ascii=False), encoding="utf-8")
        print(q["id"], q["group"], "generated" if a.generated else f"NOT generated ({a.error})", a.verification_outcome, flush=True)
        time.sleep(6)
    return 0
raise SystemExit(main())
