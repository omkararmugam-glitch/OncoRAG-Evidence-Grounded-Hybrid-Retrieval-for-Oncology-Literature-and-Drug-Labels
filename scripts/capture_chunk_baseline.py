"""
Capture a chunking baseline for the original three tiers.

WHY THERE ARE TWO BASELINES NOW
-------------------------------
`evaluation/baseline_small/chunk_metadata_v1_small.json` was captured before
the 4,000-document scale-up. Its job is the ADDITIVITY GUARANTEE: the section
families added for research articles and trial records are only safe if they
leave the original tiers' chunking byte-identical, and "byte-identical" is a
claim about the OLD documents, so it has to be checked against a saved copy.

The data-fidelity audit then changed the original tiers' documents on purpose:
seven cleaner defects were fixed, so a drug label's p-values, separators and
line breaks are no longer what they were, and `hard_split` stopped flattening
oversized tables onto one line. 451 chunk fields across the original tiers
differ from v1 as a direct result - 159 of them in tables or lists.

That is the audit working, not a regression. But it means v1 can no longer
serve as the comparison point: every future run would fail against it for
reasons already investigated and accepted.

So v1 is KEPT, unchanged, because the pre-scale retrieval numbers are quoted
against the corpus it describes and rewriting it would falsify that record.
A second baseline is captured here, and the additivity guarantee continues
from it. The file records which commit and which audit produced it, so the
next person can see why there are two.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.chunking import chunk_documents  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.ingestion import load_documents  # noqa: E402

ORIGINAL_TIERS = ("clinical_reference", "patient_facing", "wikipedia_general")
BASELINE_DIR = CONFIG.project_root / "evaluation" / "baseline_small"
V1 = BASELINE_DIR / "chunk_metadata_v1_small.json"


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=CONFIG.project_root,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(
        BASELINE_DIR / "chunk_metadata_v2_post_audit.json"))
    parser.add_argument("--documents-from-v1", action="store_true", default=True,
                        help="restrict to the documents v1 covers, so the two "
                             "baselines describe the same document set")
    args = parser.parse_args()

    wanted: set[str] | None = None
    if args.documents_from_v1 and V1.exists():
        v1 = json.loads(V1.read_text(encoding="utf-8"))
        wanted = {
            chunk["document_id"] for chunk in v1["chunks"]
            if chunk["source_tier"] in ORIGINAL_TIERS
        }

    documents = [
        document for document in load_documents(CONFIG)
        if document.source_tier in ORIGINAL_TIERS
        and (wanted is None or document.document_id in wanted)
    ]
    if not documents:
        raise SystemExit("no documents from the original tiers are on disk")

    chunks = chunk_documents(documents, CONFIG)
    payload = {
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "tiers": list(ORIGINAL_TIERS),
        "documents": len(documents),
        "count": len(chunks),
        "why": (
            "Second chunking baseline for the original three tiers, captured "
            "after the data-fidelity audit. v1 describes the pre-scale corpus "
            "and is kept unchanged because the pre-scale retrieval numbers are "
            "quoted against it. The audit changed these documents deliberately "
            "- seven cleaner defects fixed, and hard_split no longer flattens "
            "an oversized table onto one line - so 451 chunk fields differ "
            "from v1, 159 of them in tables or lists. The additivity guarantee "
            "for any future section family continues from THIS file."
        ),
        "chunks": [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "source_tier": chunk.source_tier,
                "title": chunk.title,
                "section": chunk.section,
                "text": chunk.text,
                "token_count": chunk.token_count,
                "indexed_text": chunk.for_indexing(),
                "section_role": getattr(chunk, "section_role", None),
            }
            for chunk in chunks
        ],
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    print(f"  {len(documents):,} documents, {len(chunks):,} chunks "
          f"from {', '.join(ORIGINAL_TIERS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
