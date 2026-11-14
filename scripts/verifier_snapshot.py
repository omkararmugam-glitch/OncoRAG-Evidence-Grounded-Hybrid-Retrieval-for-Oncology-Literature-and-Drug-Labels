"""
Run the verifier, as it stands, over stored answers and write every finding.

No model calls: the verifier is deterministic, so a snapshot taken before a
change and one taken after it differ only by the change. That is what makes a
before/after comparison of a verifier fix a measurement and not a new sample.

Each row keeps the verifier's sentence split as well as its findings, so the
PASSED sentences can be sampled later from exactly the population the verifier
judged, with the same citation numbers it saw.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from self_correction_ab import blocks_of  # noqa: E402

from src import answer_verifier  # noqa: E402
from src.answer_verifier import split_sentences, verify_answer  # noqa: E402
from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"


def snapshot_row(row: dict) -> dict:
    blocks = blocks_of(row)
    report = verify_answer(row["answer"], blocks, question=row["question"],
                           support_floor=CONFIG.verify_support_floor)
    sentences = split_sentences(row["answer"])
    return {
        "id": row["id"],
        "group": row["group"],
        "question": row["question"],
        "refused": bool(row.get("refused")),
        "blocking": len(report.blocking),
        "would_withhold": len(report.blocking) > 0 and not row.get("refused"),
        "summary": report.summary(),
        "findings": [
            {
                "check": f.check, "severity": f.severity, "token": f.token,
                "detail": f.detail, "section": f.section,
                "citations": list(f.cited), "sentence": f.sentence,
            }
            for f in report.findings
        ],
        "sentences": [
            {
                "text": s.text, "citations": list(s.citations),
                "section": s.section, "in_sources": s.in_sources,
                "in_example": s.in_example,
            }
            for s in sentences
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(RESULTS / "hallucination_suite.json"))
    parser.add_argument("--out", required=True)
    parser.add_argument("--verifier", default="",
                        help="path to another copy of answer_verifier.py, to "
                             "score the same answers with an earlier verifier")
    args = parser.parse_args()

    if args.verifier:
        # Loaded under the `src` package so its relative imports resolve to
        # the CURRENT context_builder and drug list: only the verifier differs.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "src.answer_verifier_other", args.verifier)
        other = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = other
        spec.loader.exec_module(other)
        global verify_answer, split_sentences, answer_verifier
        verify_answer, split_sentences = other.verify_answer, other.split_sentences
        answer_verifier = other

    stored = json.loads(Path(args.source).read_text(encoding="utf-8"))
    rows = [r for r in stored["rows"] if r.get("answer") and r.get("cited_blocks")]
    out_rows = [snapshot_row(r) for r in rows]

    source_hash = hashlib.sha256(
        Path(answer_verifier.__file__).read_bytes()).hexdigest()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "source": str(Path(args.source).name),
        "verifier_sha256": source_hash,
        "support_floor": CONFIG.verify_support_floor,
        "answers": len(out_rows),
        "rows": out_rows,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    prose = [r for r in out_rows if not r["refused"]]
    findings = sum(len(r["findings"]) for r in out_rows)
    print(f"wrote {out}")
    print(f"  {len(out_rows)} answers ({len(prose)} prose, "
          f"{len(out_rows) - len(prose)} refusals), {findings} findings, "
          f"{sum(r['would_withhold'] for r in out_rows)} would be withheld")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
