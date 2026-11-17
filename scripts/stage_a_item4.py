"""Stage A item 4: the 9 loosely related hand-read passages beside their sections, with 95% Wilson intervals."""
from __future__ import annotations
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round((c - m) * 100, 1), round((c + m) * 100, 1)


def main() -> int:
    h = json.loads((ROOT / "evaluation/depth_review_handread.json").read_text(encoding="utf-8"))
    recs = json.loads((ROOT / "evaluation/results/depth_review_expansions.json").read_text(encoding="utf-8"))["records"]
    chunks = {c["chunk_id"]: c for c in json.loads((ROOT / "data/indexes/chunk_metadata.json").read_text(encoding="utf-8"))["chunks"]}
    t = h["tally"]; n = sum(t.values())
    L = ["# Stage A item 4: the loosely related passages, beside their sections", "",
         f"Spot-check of {n} shown passages, **selected by Claude** (seeded draw, one reader, not independent, not an audit).", "",
         "| Verdict | n | Share | 95% Wilson interval |", "|---|---|---|---|"]
    for key, label in (("fit", "fit"), ("loosely", "loosely related"), ("off", "off-topic")):
        k = t.get(key, 0)
        lo, hi = wilson(k, n)
        L.append(f"| {label} | {k} | {k / n:.1%} | {lo}% to {hi}% |")
    lo, hi = wilson(n - t.get("off", 0), n)
    L += [f"| not off-topic (fit + loosely) | {n - t.get('off', 0)} | {(n - t.get('off', 0)) / n:.1%} | {lo}% to {hi}% |", "",
          "With 40 passages the interval is wide: the true fit rate could be anywhere in the range shown.", ""]
    for r in h["rows"]:
        if r["verdict"] == "fit":
            continue
        rec = next((x for x in recs if x["answer_id"] == r["answer_id"] and x["depth"] == r["depth"]), None)
        c = chunks[r["chunk_id"]]
        L += [f"## #{r['n']} ({r['depth']}): {r['note']}", "",
              f"**Section it expands** ({rec['heading'] if rec else '?'}), from question \"{rec['question'][:120] if rec else '?'}\":", "",
              "> " + (rec["section_text"][:420].replace("\n", " ") if rec else "(not found)"), "",
              f"**Passage shown** ({c['title']} / {c['section']}):", "",
              "> " + c["text"][:420].replace("\n", " "), ""]
    (ROOT / "evaluation/results/stage_a_loosely_related.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:12]))
    return 0
raise SystemExit(main())
