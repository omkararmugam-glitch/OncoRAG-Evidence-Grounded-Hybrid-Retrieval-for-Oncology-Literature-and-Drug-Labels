"""Does numpy exact search reproduce what FAISS retrieved?

Replays the whole pipeline for the 62-question battery with a provider that generates nothing (no model call),
and compares the retrieved chunk ids and rerank scores with the stored v13 re-run traces, which FAISS produced.
Order is compared too; a row whose set and scores match but whose order differs is reported separately.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rag.orchestrator.numpy_index import load_vector_index  # noqa: E402
from src.bm25_index import BM25Index  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.hybrid_retrieval import HybridRetriever  # noqa: E402
from src.llm_provider import LLMResponse  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402


class Silent:
    name = model = "none"

    def generate(self, system_prompt, user_prompt):
        return LLMResponse(text="", provider="none", model="none", ok=False, error="parity check")


def main() -> int:
    retriever = HybridRetriever(load_vector_index(), BM25Index.load(CONFIG))
    pipeline = RAGPipeline(retriever=retriever, provider=Silent())
    compared = identical = same_set = 0
    for path in sorted((ROOT / "evaluation/results/v13_rerun_outputs").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        stored = [(r["chunk_id"], round(r["rerank_score"], 3)) for r in row["retrieval_trace"]["retrieved"]]
        if not stored:
            continue
        now = [(i.chunk.chunk_id, round(i.rerank_score, 3)) for i in pipeline.answer(row["question"]).retrieved]
        compared += 1
        identical += now == stored
        same_set += sorted(now) == sorted(stored)
        if sorted(now) != sorted(stored):
            print("differs:", row["id"], "stored", len(stored), "now", len(now), "shared", len(set(stored) & set(now)))
    print(f"of {compared} questions: identical in order {identical}, same chunks and scores {same_set}")
    return 0 if same_set == compared else 1


if __name__ == "__main__":
    raise SystemExit(main())
