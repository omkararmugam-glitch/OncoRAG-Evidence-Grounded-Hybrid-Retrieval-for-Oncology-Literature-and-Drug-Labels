"""
Part 6: retrieval regression across the corpus rebuild.

  INDEX_DIR=data/indexes      python scripts/index_regression_compare.py --run before
  INDEX_DIR=data/indexes_v12  python scripts/index_regression_compare.py --run after
  python scripts/index_regression_compare.py --compare

Every question that names an expected document (eval_dataset, the chunk-grounded set
and the v1.0 battery) is retrieved on each index with the production settings, and
we record the rank of the expected DOCUMENT in the final top-k. A question is
"previously retrievable" if the document was in the top-k before. STOP rule: if more
than 5% of those lose it, the offending cleaner change is reverted.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

EVAL = Path(CONFIG.project_root) / "evaluation"
OUT = EVAL / "results"


def questions() -> list[dict]:
    qs = []
    d = json.loads((EVAL / "eval_dataset.json").read_text(encoding="utf-8"))
    for q in d["questions"]:
        docs = q.get("relevant_documents") or []
        if q.get("answerable", True) and docs:
            qs.append({"set": "eval_dataset", "id": q["id"], "question": q["question"],
                       "expected": [x.removesuffix(".md") for x in docs]})
    s = json.loads((EVAL / "scale_eval_set.json").read_text(encoding="utf-8"))
    for i, q in enumerate(s["sets"]["chunk_grounded"]["questions"]):
        qs.append({"set": "chunk_grounded", "id": f"cg-{i}", "question": q["question"],
                   "expected": [q["document_id"]]})
    b = json.loads((EVAL / "final_battery.json").read_text(encoding="utf-8"))
    for q in b["questions"]:
        if q.get("document"):
            qs.append({"set": "v1_battery", "id": q["id"], "question": q["question"],
                       "expected": [q["document"].removesuffix(".md")]})
    return qs


def run(tag: str) -> None:
    from src.hybrid_retrieval import HybridRetriever
    r = HybridRetriever.load(CONFIG)
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    rows = []
    for q in questions():
        got = r.retrieve(q["question"], method=method, top_k=CONFIG.final_top_k)
        docs = [x.chunk.document_id for x in got]
        base = [d.rsplit("/", 1)[-1] for d in docs]
        exp = [e.rsplit("/", 1)[-1] for e in q["expected"]]
        ranks = [base.index(e) + 1 for e in exp if e in base]
        rows.append({**q, "rank": min(ranks) if ranks else None, "top_docs": docs[:5]})
    (OUT / f"index_regression_{tag}.json").write_text(
        json.dumps({"index_dir": str(CONFIG.index_dir), "rows": rows}, indent=1), encoding="utf-8")
    print(tag, len(rows), "questions;", sum(1 for x in rows if x["rank"]), "retrieved")


def compare() -> int:
    a = {r["id"] + r["set"]: r for r in json.loads((OUT / "index_regression_before.json").read_text("utf-8"))["rows"]}
    b = {r["id"] + r["set"]: r for r in json.loads((OUT / "index_regression_after.json").read_text("utf-8"))["rows"]}
    prev = [k for k, r in a.items() if r["rank"]]
    lost = [k for k in prev if not b[k]["rank"]]
    gained = [k for k, r in a.items() if not r["rank"] and b[k]["rank"]]
    moved = [k for k in prev if b[k]["rank"] and b[k]["rank"] != a[k]["rank"]]
    print(f"questions {len(a)}; previously retrievable {len(prev)}; lost {len(lost)} "
          f"({100 * len(lost) / max(1, len(prev)):.2f}%); gained {len(gained)}; rank changed {len(moved)}")
    for s in sorted({r["set"] for r in a.values()}):
        ks = [k for k in prev if a[k]["set"] == s]
        print(f"  {s}: previously retrievable {len(ks)}, lost {sum(1 for k in ks if k in lost)}, "
              f"rank changed {sum(1 for k in ks if k in moved)}")
    for k in lost:
        print("  LOST:", a[k]["set"], a[k]["id"], a[k]["expected"], "|", a[k]["question"][:80])
    for k in moved:
        print("  moved", a[k]["id"], a[k]["rank"], "->", b[k]["rank"])
    (OUT / "index_regression_compare.json").write_text(json.dumps(
        {"questions": len(a), "previously_retrievable": len(prev), "lost": [a[k] | {"after": b[k]["rank"]} for k in lost],
         "gained": len(gained), "rank_changed": [{"id": a[k]["id"], "set": a[k]["set"], "before": a[k]["rank"],
                                                 "after": b[k]["rank"]} for k in moved]}, indent=1), encoding="utf-8")
    return 0 if len(lost) <= 0.05 * len(prev) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--compare", action="store_true")
    args = ap.parse_args()
    if args.run:
        run(args.run)
    if args.compare:
        raise SystemExit(compare())
