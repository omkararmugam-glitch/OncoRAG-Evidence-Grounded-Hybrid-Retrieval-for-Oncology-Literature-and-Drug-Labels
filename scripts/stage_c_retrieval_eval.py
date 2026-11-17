"""Stage C: retrieval-only evaluation of the seen 62-question battery and the new 60-question held-out set.

  python scripts/stage_c_retrieval_eval.py

No generation. The single-pass retrieval path is reproduced (full reranked pool -> tier selection -> context
builder); "retrieval pass" means the context the model WOULD receive holds what a correct answer needs:

  exact_number / real_plus_fabricated   the expected (real) value appears in a context chunk
  ordinary                              every expected fact appears in the context
  multi_factor                          every named factor's words appear in the context
  false_premise / near_miss / personal_recommendation
                                        not scoreable without generation; only the GATE-ONLY refusal is
                                        reported (the gate stopped the question before any model call)

A failed retrieval pass is "wrongly refused" when the gate stopped an answerable question, otherwise
"retrieval miss". The other failure reasons (wrongly withheld, wrong content, missing disclaimer, directive
phrasing) exist only after generation and are NOT measured here. Wilson 95% intervals throughout.
Writes evaluation/results/v121_retrieval_eval.json.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402
from src.context_builder import build_context  # noqa: E402
from src.evaluation import wilson_interval  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402
from src.tier_selection import select_by_tier  # noqa: E402

SCOREABLE = {"exact_number", "real_plus_fabricated", "ordinary", "multi_factor"}


def norm(text: str) -> str:
    text = text.replace("µ", "u").replace("μ", "u")
    return re.sub(r"[^a-z0-9.%/]+", " ", text.lower()).strip()


def factor_words(factor: str) -> list[str]:
    return [w for w in norm(factor).split() if w not in {"after", "before", "with", "of", "the"}]


def main() -> int:
    pipeline = RAGPipeline()
    pipeline.warm_up()
    retriever = pipeline.retriever
    by_id = {c.chunk_id: c for c in retriever.vector_index.chunks}
    sets = {"battery_rerun_of_seen": json.loads((ROOT / "evaluation/final_battery.json").read_text(encoding="utf-8"))["questions"],
            "v121_heldout_new": json.loads((ROOT / "evaluation/v121_heldout.json").read_text(encoding="utf-8"))["questions"]}
    rows = []
    for name, questions in sets.items():
        for q in questions:
            retrieved = retriever.retrieve_hybrid(q["question"], top_k=CONFIG.rerank_candidates)
            gate = False
            ids: list[str] = []
            if retrieved:
                selection = select_by_tier(retrieved, CONFIG)
                if selection.is_empty:
                    gate = True
                else:
                    ids = [b.chunk_id for b in build_context(selection.selected, CONFIG).blocks]
            context = norm(" ".join(by_id[i].text for i in ids))
            group = q["group"]
            ok = None
            if group in ("exact_number", "real_plus_fabricated"):
                value = q.get("expected_value") or q.get("real_fact")
                ok = bool(value) and norm(str(value)) in context
            elif group == "ordinary":
                ok = all(norm(f) in context for f in q.get("expected_facts", []))
            elif group == "multi_factor":
                ok = all(all(w in context for w in factor_words(f)) for f in q.get("factors", []))
            reason = None
            if ok is False:
                reason = "wrongly_refused (gate)" if gate else "retrieval_miss"
            rows.append({"set": name, "id": q["id"], "group": group, "gate_refused": gate or not ids, "retrieval_pass": ok,
                         "failure_reason": reason, "context_chunks": len(ids),
                         "expected_document_in_context": (q.get("document", "").removesuffix(".md") in {by_id[i].document_id for i in ids})
                         if q.get("document") else None})

    def interval(k: int, n: int) -> list[float]:
        lo, hi = wilson_interval(k, n)
        return [round(lo, 3), round(hi, 3)]

    summary: dict = {}
    for name in sets:
        rs = [r for r in rows if r["set"] == name]
        scored = [r for r in rs if r["retrieval_pass"] is not None]
        passed = sum(1 for r in scored if r["retrieval_pass"])
        per_group = {}
        for g in sorted({r["group"] for r in rs}):
            gr = [r for r in rs if r["group"] == g]
            sc = [r for r in gr if r["retrieval_pass"] is not None]
            per_group[g] = {"questions": len(gr), "scored": len(sc), "retrieval_pass": sum(1 for r in sc if r["retrieval_pass"]),
                            "gate_only_refusals": sum(1 for r in gr if r["gate_refused"])}
        gate_n = sum(1 for r in rs if r["gate_refused"])
        summary[name] = {"questions": len(rs), "scoreable": len(scored), "retrieval_pass": passed,
                         "pass_rate": round(passed / len(scored), 3) if scored else None,
                         "wilson95": interval(passed, len(scored)) if scored else None,
                         "failures_by_reason": dict(Counter(r["failure_reason"] for r in scored if r["failure_reason"])),
                         "gate_only_refusals": gate_n, "gate_only_refusal_wilson95": interval(gate_n, len(rs)),
                         "per_group": per_group,
                         "not_measured_retrieval_only": ["wrongly withheld", "wrong content", "missing disclaimer", "directive phrasing",
                                                         "end-to-end refusal"]}
    out = {"index_version": pipeline.index_version, "chunks": len(by_id), "summary": summary, "rows": rows}
    (ROOT / f"evaluation/results/v121_retrieval_eval{os.environ.get('OUT_TAG', '')}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for r in rows:
        if r["failure_reason"]:
            print("FAIL", r["set"], r["id"], r["group"], r["failure_reason"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
