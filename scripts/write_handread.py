"""Record my hand-read of the 40 sampled expansion passages (depth review, item 7).

  python scripts/write_handread.py

The sample is `evaluation/results/depth_review_handread_sample.md` (seeded, 40 passages
beside the section each expands). Every passage was read against its section: does it
concern the named cancer type, drug, stage or biomarker? Three verdicts:

  fit       concerns the section's cancer type, drug or stage and the topic asked about
  loosely   the right disease or drug, but a neighbouring topic, population or product
  off       about a different cancer type, drug or stage

One reader (Claude), a SPOT-CHECK of 40 of the shown passages, not an audit of all of them.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOOSELY = {
    1: "MRD in myeloma, under an MRD-in-AML trial section",
    5: "elotuzumab pregnancy text, under a myeloma trial section naming the same drug",
    6: "childhood soft tissue sarcoma page, under an adult soft tissue sarcoma section",
    19: "melanoma of unknown primary, under a stage IV melanoma survival section",
    26: "childhood nasopharyngeal cancer, under an adult nasopharyngeal trial section",
    34: "childhood AML survivorship, under a relapsed childhood AML section",
    35: "lymphedema diagnostic testing, under a manual lymph drainage trial section",
    37: "overtreatment of cT1-2N0 colorectal cancer, under a stage II high-risk section",
    39: "ovarian cell classification, under an early/advanced grouping section",
}


def main() -> int:
    ids = json.loads((ROOT / "evaluation" / "results" / "depth_review_handread_ids.json").read_text(encoding="utf-8"))
    rows = []
    for row in ids:
        n = row["n"]
        rows.append({**row, "verdict": "loosely" if n in LOOSELY else "fit", "note": LOOSELY.get(n, "")})
    out = {"judged_by": "Claude, 2026-11-16 (one reader; a spot-check of 40 shown passages)",
           "tally": dict(Counter(r["verdict"] for r in rows)), "rows": rows}
    (ROOT / "evaluation" / "depth_review_handread.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(out["tally"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
