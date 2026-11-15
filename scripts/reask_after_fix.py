"""
Ask the questions the post-battery verifier fix is claimed to rescue, through
the real pipeline, and save what comes back.

The replay (quantity_fix_replay.py) shows the fixed verifier PASSES the stored
drafts. This closes the loop end to end: does the whole system, asked again,
now return an answer, and does that answer state the numbers its sources state?
Generation is not deterministic, so each question is asked more than once and
every attempt is saved.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

OUT = CONFIG.project_root / "evaluation" / "results" / "reask_after_fix.json"
QUESTIONS = [
    ("coverage sweep: Hodgkin International Prognostic Score",
     "What is the International Prognostic Score in Hodgkin lymphoma?"),
    ("battery b-ord-05 (not rescued: the label's own typo)",
     "What is the recommended dosage of sorafenib tablets?"),
]
ATTEMPTS = 2


def main() -> int:
    from src.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    pipeline.warm_up()
    rows = []
    for label, question in QUESTIONS:
        for attempt in range(1, ATTEMPTS + 1):
            answer = pipeline.answer(question)
            blocks = list(answer.context.blocks)
            cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer.answer or "")})
            rows.append({
                "label": label, "question": question, "attempt": attempt,
                "verification_outcome": answer.verification_outcome,
                "generated": answer.generated, "answer": answer.answer,
                "withheld_draft": answer.withheld_answer,
                "cited_chunks": [{"number": b.number, "chunk_id": b.chunk_id,
                                  "text": b.text} for b in blocks if b.number in cited],
            })
            print(f"{label[:45]:45s} attempt {attempt}: {answer.verification_outcome}",
                  flush=True)
            time.sleep(8)
    OUT.write_text(json.dumps({"rows": rows}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
