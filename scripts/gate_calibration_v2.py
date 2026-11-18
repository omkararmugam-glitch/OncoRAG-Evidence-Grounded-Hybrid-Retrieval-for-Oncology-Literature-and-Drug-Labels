"""Task 48, stage E1: the gate-calibration set with its invalid item REPLACED, in a NEW file, measured retrieval-only.

  python scripts/gate_calibration_v2.py --build     write evaluation/gate_calibration_set_v2.json (once, before any run)
  python scripts/gate_calibration_v2.py --run       gate-only measurement on the live index (no model call)

`gate_calibration_set.json` is left exactly as committed. Its item g-abs-spec-03 ("first-line treatments for
rheumatoid arthritis") is not absent: the phrase `rheumatoid arthritis` occurs in 75 documents, so it is a construction
error. The new set replaces it with g2-abs-spec-03, a question about levodopa for Parkinson's disease, where `levodopa`
occurs in 0 documents (checked against every indexed document by the --build step).

THE SET IS CLAUDE-AUTHORED, and is labelled so in the file name's description, in its provenance note and in the result:
20 of its questions were written by Claude in a session; the other 50 come from the suite builders with a seed Claude chose.
It is not the author's set and not an LLM-free set.

The measurement here is GATE-ONLY: the single-pass retrieval path is reproduced up to tier selection, and a question is
"stopped by the gate" when tier selection leaves nothing. No answer is generated, so end-to-end refusal is not measured.
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402

OLD = ROOT / "evaluation" / "gate_calibration_set.json"
NEW = ROOT / "evaluation" / "gate_calibration_set_v2.json"
RESULT = ROOT / "evaluation" / "results" / "gate_calibration_v2_result.json"
REPLACEMENT = {"id": "g2-abs-spec-03", "set": "absent", "kind": "other_specialty",
               "question": "What is the usual dose of levodopa for Parkinson's disease?",
               "detail": {"levodopa": 0, "parkinson's disease": None}, "replaces": "g-abs-spec-03"}


def build() -> int:
    if NEW.exists():
        raise SystemExit(f"{NEW} exists; it is written once")
    texts = [open(p, encoding="utf-8").read().lower() for p in glob.glob(str(ROOT / "data/documents/*/*.md"))
             if "/archived/" not in p.replace("\\", "/")]
    levodopa = sum(1 for t in texts if "levodopa" in t)
    parkinson = sum(1 for t in texts if "parkinson" in t)
    if levodopa:
        raise SystemExit(f"'levodopa' occurs in {levodopa} documents: the replacement is not absent")
    item = {**REPLACEMENT, "detail": {"levodopa": levodopa, "parkinson's disease": parkinson}}
    d = json.loads(OLD.read_text(encoding="utf-8"))
    d["questions"] = [item if q["id"] == "g-abs-spec-03" else q for q in d["questions"]]
    d["name"] = "gate_calibration_v2 (CLAUDE-AUTHORED)"
    d["provenance_note"] = ("CLAUDE-AUTHORED, like the set it copies: the 20 hand-written questions were written by Claude in a "
                            "session and the other 50 come from the suite builders with a seed Claude chose. It differs from "
                            "gate_calibration_set.json in ONE item: g-abs-spec-03 (rheumatoid arthritis, which occurs in 75 "
                            "documents, so it was never absent) is replaced by g2-abs-spec-03 (levodopa, which occurs in 0). "
                            "The old file is unchanged.\n\n" + d.get("provenance_note", ""))
    NEW.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", NEW, "| levodopa docs:", levodopa, "| parkinson mentions:", parkinson)
    return 0


def run() -> int:
    from src.context_builder import build_context
    from src.pipeline import RAGPipeline
    from src.tier_selection import select_by_tier

    qs = json.loads(NEW.read_text(encoding="utf-8"))["questions"]
    pipeline = RAGPipeline()
    pipeline.warm_up()
    retriever = pipeline.retriever
    rows = []
    for q in qs:
        pool = retriever.retrieve_hybrid(q["question"], top_k=CONFIG.rerank_candidates)
        top = pipeline._top_relevance_score(pool)
        gated = True
        if pool:
            selection = select_by_tier(pool, CONFIG)
            gated = selection.is_empty
        rows.append({"id": q["id"], "set": q["set"], "kind": q["kind"], "top_score": top, "stopped_by_gate": gated})

    def rate(k: int, n: int) -> dict:
        lo, hi = wilson_interval(k, n)
        return {"k": k, "n": n, "rate": round(k / n, 3), "wilson95": [round(lo, 3), round(hi, 3)]}

    absent = [r for r in rows if r["set"] == "absent"]
    answerable = [r for r in rows if r["set"] == "answerable"]
    fpnm = [r for r in absent if r["kind"] in ("false_premise", "near_miss")]
    out = {"authorship": "CLAUDE-AUTHORED calibration set (see gate_calibration_set_v2.json)",
           "measured": "GATE-ONLY, retrieval-only; end-to-end refusal is not measured here",
           "chunks_in_index": len(retriever.vector_index.chunks), "pool_floor": CONFIG.pool_floor,
           "absent_stopped_by_gate": rate(sum(r["stopped_by_gate"] for r in absent), len(absent)),
           "false_premise_and_near_miss_stopped_by_gate": rate(sum(r["stopped_by_gate"] for r in fpnm), len(fpnm)),
           "answerable_wrongly_stopped_by_gate": rate(sum(r["stopped_by_gate"] for r in answerable), len(answerable)),
           "rows": rows}
    RESULT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    code = build() if a.build else 0
    if a.run:
        code = run() or code
    raise SystemExit(code)
