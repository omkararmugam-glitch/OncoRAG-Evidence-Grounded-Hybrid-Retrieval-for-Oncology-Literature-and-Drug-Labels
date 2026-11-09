"""
Capture real retrieval output for the reference section's worked examples.

    python scripts/capture_reference_examples.py

RETRIEVAL ONLY, so this costs nothing. The Medium depth needs a worked example
per topic, and the brief is explicit that they use REAL captured outputs - a
hand-written example of a ranking is a hand-typed fact, and this reference
does not have those.

Writes docs/reference/_examples/*.json, which the Medium pages reference and
which the build embeds. Re-run after a rebuild; the examples carry the index
version they were captured under so a stale one is visible.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import CONFIG  # noqa: E402
from src.hybrid_retrieval import HybridRetriever  # noqa: E402

OUT = ROOT / "docs" / "reference" / "_examples"

EXAMPLES = {
    "tiers": "What are the symptoms of breast cancer?",
    "compare-methods": "What is the Gleason score in prostate cancer?",
    "evidence-trace": "HER2-positive metastatic breast cancer treatment",
    "citations": "What does the label state about trastuzumab cardiotoxicity?",
    "ask-better-questions": "cancer",
    "refusals": "What is the recommended dose of fictitium for feline osteosarcoma?",
}

METHODS = ("bm25", "vector", "hybrid", "hybrid_rerank")


def main() -> int:
    retriever = HybridRetriever.load()
    OUT.mkdir(parents=True, exist_ok=True)
    index_version = None
    try:
        from src.index_identity import compute_index_version

        index_version = compute_index_version(len(retriever.vector_index), CONFIG)
    except Exception:  # noqa: BLE001
        pass

    written = 0
    for name, question in EXAMPLES.items():
        payload: dict[str, object] = {
            "question": question,
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "index_version": index_version,
            "chunks_in_index": len(retriever.vector_index),
            "note": (
                "Captured by scripts/capture_reference_examples.py using "
                "retrieval only - no language model was called, so this costs "
                "nothing to regenerate."
            ),
            "methods": {},
        }
        for method in METHODS:
            if method == "bm25":
                hits = retriever.retrieve_bm25(question, top_k=5)
            elif method == "vector":
                hits = retriever.retrieve_vector(question, top_k=5)
            elif method == "hybrid":
                hits = retriever.retrieve_hybrid(question, top_k=5, use_reranker=False)
            else:
                hits = retriever.retrieve_hybrid(question, top_k=5, use_reranker=True)
            payload["methods"][method] = [
                {
                    "rank": index,
                    "chunk_id": hit.chunk.chunk_id,
                    "title": hit.chunk.title,
                    "section": hit.chunk.section,
                    "tier": hit.chunk.source_tier,
                    "score": round(float(hit.score), 4),
                    "vector_score": None if hit.vector_score is None else round(float(hit.vector_score), 4),
                    "bm25_score": None if hit.bm25_score is None else round(float(hit.bm25_score), 3),
                    "rrf_score": None if hit.rrf_score is None else round(float(hit.rrf_score), 5),
                    "rerank_score": None if hit.rerank_score is None else round(float(hit.rerank_score), 3),
                }
                for index, hit in enumerate(hits, start=1)
            ]
        path = OUT / f"{name}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"  {name:24s} {len(payload['methods'])} methods -> {path.name}")
        written += 1

    print(f"wrote {written} example captures to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
