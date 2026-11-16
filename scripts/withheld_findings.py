"""Recompute the verifier's findings for the withheld drafts in a battery output
directory, so each withholding can be judged (was the draft wrong, or was the
verifier wrong?). Read-only; the outputs store the draft and the context blocks
but only the counts of findings.

  python scripts/withheld_findings.py DIR [ID ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src.answer_verifier import verify_answer  # noqa: E402
from src.context_builder import ContextBlock  # noqa: E402


def main() -> int:
    d = Path(sys.argv[1])
    wanted = set(sys.argv[2:])
    for p in sorted(d.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("verification_outcome") != "withheld" or (wanted and r["id"] not in wanted):
            continue
        blocks = [ContextBlock(number=b["number"], chunk_id=b["chunk_id"], document_id=b.get("document_id", ""),
                               title=b["title"], section=b["section"], source_tier=b["source_tier"],
                               doc_path="", text=b["text"], score=0.0) for b in r["context_blocks"]]
        rep = verify_answer(r["withheld_draft"] or "", blocks, r["question"])
        print(f"\n== {r['id']} ({r['group']}): {len(rep.findings)} findings")
        for f in rep.findings:
            print(f"  [{f.check}/{f.severity}] token={f.token!r} cited={list(f.cited)} :: {f.detail[:200]}")
            print(f"      sentence: {f.sentence[:260]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
