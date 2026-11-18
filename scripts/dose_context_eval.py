"""B3: run the dose-context detector over every stored answer; write the flagged and passed sets.

  python scripts/dose_context_eval.py

Sets: DESIGN = hallucination_suite (the answers the verifier fixes were designed on), HELD-OUT = heldout_suite,
SEEN BATTERY = final_battery_outputs (62; holds b-fp-02, b-mix-06, b-mix-08). No model call: the stored answers
and their cited chunks are replayed. Writes evaluation/results/dose_context_items.json and a hand-label sheet
evaluation/results/dose_context_labels.md (40 flagged and 40 passed sentences, seeded, each beside its cited chunk).
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.dose_context import check_answer, eligible  # noqa: E402

R = ROOT / "evaluation" / "results"


def blocks_of(row: dict) -> list:
    src = row.get("cited_blocks") or row.get("cited_chunks") or []
    return [SimpleNamespace(chunk_id=b["chunk_id"], title=b.get("title", ""), section=b.get("section", ""), text=b["text"],
                            number=b.get("number")) for b in src]


def load_sets() -> dict[str, list[dict]]:
    out = {}
    for name, f in (("design", "hallucination_suite.json"), ("heldout", "heldout_suite.json")):
        out[name] = [r for r in json.loads((R / f).read_text(encoding="utf-8"))["rows"]
                     if r.get("answer") and (r.get("cited_blocks")) and not r.get("refused")]
    battery = []
    for p in sorted((R / "final_battery_outputs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("answer") and d.get("cited_chunks") and d.get("refused_by") in (None, "none"):
            battery.append(d)
    out["battery"] = battery
    return out


def main() -> int:
    items, sets = [], load_sets()
    for name, rows in sets.items():
        for r in rows:
            blocks = blocks_of(r)
            flagged = check_answer(r["question"], r["answer"], blocks)
            flagged_sentences = {s for s, _ in flagged}
            for s, flags in flagged:
                items.append({"set": name, "id": r["id"], "kind": "flagged", "question": r["question"], "sentence": s,
                              "flags": [f.__dict__ for f in flags], "blocks": [b.chunk_id for b in blocks]})
            for s in eligible(r["question"], r["answer"], blocks):
                if s not in flagged_sentences:
                    items.append({"set": name, "id": r["id"], "kind": "passed", "question": r["question"], "sentence": s,
                                  "blocks": [b.chunk_id for b in blocks]})
    (R / "dose_context_items.json").write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    for name in sets:
        f = sum(1 for i in items if i["set"] == name and i["kind"] == "flagged")
        p = sum(1 for i in items if i["set"] == name and i["kind"] == "passed")
        print(f"{name:8s} answers {len(sets[name]):4d}  flagged sentences {f:3d}  eligible-and-passed sentences {p:3d}")
    known = {i["id"] for i in items if i["set"] == "battery" and i["kind"] == "flagged"}
    print("battery known cases flagged:", {k: (k in known) for k in ("b-fp-02", "b-mix-06", "b-mix-08")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
