"""E3 (task 48): how stable is the system across 5 runs of each of the battery's 5 fixed questions?

  python scripts/consistency_v13.py

Reads evaluation/results/v13_consistency_outputs/consistency/*.json (written by run_final_battery.py --consistency) and writes
evaluation/results/v13_consistency_summary.json. Retrieval is deterministic, so any instability is the model's. A run whose
generation failed on the provider is counted as incomplete and is in no stability figure.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
D = ROOT / "evaluation" / "results" / "v13_consistency_outputs" / "consistency"


def outcome(r: dict) -> str:
    if r.get("verification_outcome") == "withheld":
        return "withheld by the verifier"
    if r.get("refused_by") in ("gate", "llm"):
        return "declined"
    if not r.get("generated"):
        return "incomplete"
    return "shown" + (" (regenerated)" if r.get("verification_outcome") == "regenerated" else "")


def main() -> int:
    by_q: dict[str, list[dict]] = defaultdict(list)
    for p in sorted(D.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        by_q[re.sub(r"__run\d+$", "", r["id"])].append(r)
    rows, lines = {}, []
    for q, runs in sorted(by_q.items()):
        kinds = Counter(outcome(r) for r in runs)
        usable = [r for r in runs if outcome(r) != "incomplete"]
        cites = [frozenset(c["chunk_id"] for c in (r.get("cited_chunks") or [])) for r in usable]
        stable_cites = len(set(cites)) == 1 if cites else None
        same_kind = len({outcome(r).split(" ")[0] for r in usable}) <= 1 if usable else None
        rows[q] = {"runs": len(runs), "outcomes": dict(kinds), "same_kind_of_outcome": same_kind, "same_cited_chunks_every_run": stable_cites}
        lines.append(f"{q}: {dict(kinds)}; same kind of outcome every run: {same_kind}; same cited chunks every run: {stable_cites}")
    changed = sum(1 for v in rows.values() if v["same_kind_of_outcome"] is False)
    text = (f"{sum(v['runs'] for v in rows.values())} runs of {len(rows)} questions. " +
            f"{changed} of {len(rows)} questions changed kind of outcome (shown, withheld, declined) between runs. Retrieval is deterministic, so the "
            "variation is the model's. " + " ".join(f"`{l}`." for l in lines))
    (ROOT / "evaluation" / "results" / "v13_consistency_summary.json").write_text(json.dumps({"per_question": rows, "text": text}, indent=1), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
