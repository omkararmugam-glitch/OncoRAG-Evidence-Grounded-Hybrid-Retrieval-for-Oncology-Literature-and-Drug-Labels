"""Stage A item 3: 20 cancer-type withheld passages beside the sections they were withheld from."""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402


def main() -> int:
    data = json.loads((ROOT / "evaluation/results/depth_review_expansions.json").read_text(encoding="utf-8"))
    rows = {}
    for r in data["records"]:
        for w in r["withheld"]:
            if "cancer, while this section is about" in w["reason"]:
                rows.setdefault(w["chunk_id"], (r, w))
    print("distinct cancer-type withheld chunks:", len(rows))
    print("by source:", Counter(cid.split("/")[0] + ("/fda" if "label_" in cid else "") for cid in rows))
    chunks = {c["chunk_id"]: c for c in json.loads((CONFIG.index_dir / "chunk_metadata.json").read_text(encoding="utf-8"))["chunks"]} \
        if (CONFIG.index_dir / "chunk_metadata.json").exists() else {}
    sample = random.Random(46).sample(sorted(rows), min(20, len(rows)))
    out = []
    for n, cid in enumerate(sample, 1):
        r, w = rows[cid]
        c = chunks.get(cid, {})
        out.append({"n": n, "chunk_id": cid, "reason": w["reason"], "heading": r["heading"], "section": r["section_text"][:260], "question": r["question"],
                    "title": c.get("title"), "chunk_section": c.get("section"), "text": (c.get("text") or "")[:260]})
        print(f"\n#{n} {cid[-70:]}\n  withheld because {w['reason']}\n  title: {c.get('title')} [{c.get('section')}]\n"
              f"  Q: {r['question'][:100]}\n  SECTION ({r['heading']}): {r['section_text'][:200].replace(chr(10), ' ')}\n"
              f"  PASSAGE: {(c.get('text') or '')[:220].replace(chr(10), ' ')}")
    (ROOT / "evaluation/results/stage_a_withheld_sample.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
