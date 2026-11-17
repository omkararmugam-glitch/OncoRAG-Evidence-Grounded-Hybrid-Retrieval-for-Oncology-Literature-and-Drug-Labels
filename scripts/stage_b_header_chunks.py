"""Stage B: how often do header-only chunks reach the top 20 and the final context? (retrieval-only)

  python scripts/stage_b_header_chunks.py

For each of the 62 battery questions and the 20 'label states' questions
(evaluation/stage_b_label_states.json, committed before this ran):

  * retrieve the full reranked pool exactly as the single-pass pipeline does;
  * count header-only chunks (zero content words once '> ' lines and provenance phrases are
    removed) in the top 20, with their BM25 and dense ranks;
  * rebuild the final context the pipeline would have (tier selection, then context builder);
  * DISPLACEMENT: rebuild it again with header-only chunks removed from the pool first. A content
    chunk that enters the context only then, was displaced by a header chunk. A displaced chunk is
    NEEDED when it holds the expected value (battery) or is a chunk of the expected document and
    section (label questions) and the actual context holds no needed chunk.

No generation call is made. Decomposition and the factor guard are not applied (they act after
retrieval), so this is the single-pass retrieval path. Writes evaluation/results/header_chunks.json.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import CONFIG  # noqa: E402
from src.context_builder import build_context  # noqa: E402
from src.explain import content_word_count  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402
from src.tier_selection import select_by_tier  # noqa: E402
from src.source_labels import infer_source_type, source_label  # noqa: E402


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9.%]+", " ", text.lower()).strip()


def is_header(chunk) -> bool:
    return content_word_count(chunk.text) == 0


def final_blocks(retrieved: list):
    """The chunks the single-pass pipeline would put in the context (None when the gate refuses)."""
    if not retrieved:
        return []
    selection = select_by_tier(retrieved, CONFIG)
    if selection.is_empty:
        return None
    return [b.chunk_id for b in build_context(selection.selected, CONFIG).blocks]


def main() -> int:
    pipeline = RAGPipeline()
    pipeline.warm_up()
    retriever = pipeline.retriever
    chunks = retriever.vector_index.chunks
    by_id = {c.chunk_id: c for c in chunks}

    battery = json.loads((ROOT / "evaluation/final_battery.json").read_text(encoding="utf-8"))
    if isinstance(battery, dict):
        battery = next(v for v in battery.values() if isinstance(v, list))
    labels = json.loads((ROOT / "evaluation/stage_b_label_states.json").read_text(encoding="utf-8"))
    questions = ([{"id": q["id"], "set": "battery", "question": q["question"], "expected_value": q.get("expected_value"),
                   "expected_documents": [], "section": None} for q in battery]
                 + [{"id": q["id"], "set": "label_states", "question": q["question"], "expected_value": None,
                     "expected_documents": q["expected_documents"], "section": q["section"]} for q in labels])

    rows = []
    for q in questions:
        retrieved = retriever.retrieve_hybrid(q["question"], top_k=CONFIG.rerank_candidates)
        top20 = retrieved[:20]
        header_in_top = [{"rank": i + 1, "chunk_id": r.chunk.chunk_id, "dense_rank": (r.ranks or {}).get("vector"),
                          "bm25_rank": (r.ranks or {}).get("bm25"), "rerank_score": r.rerank_score,
                          "section": r.chunk.section}
                         for i, r in enumerate(top20) if is_header(r.chunk)]
        actual = final_blocks(retrieved)
        clean = final_blocks([r for r in retrieved if not is_header(r.chunk)])
        header_in_ctx = [c for c in (actual or []) if is_header(by_id[c])]

        def needed(cid: str) -> bool:
            c = by_id[cid]
            if is_header(c):
                return False
            if q["expected_value"]:
                return norm(str(q["expected_value"])) in norm(c.text)
            return c.document_id in q["expected_documents"] and q["section"].lower() in (c.section or "").lower()

        displaced = sorted(set(clean or []) - set(actual or [])) if header_in_ctx else []
        row = {**{k: q[k] for k in ("id", "set", "question")},
               "gate_refused": actual is None,
               "header_in_top20": header_in_top, "header_in_final_context": header_in_ctx,
               "context_size": len(actual or []),
               "displaced_content_chunks": displaced,
               "displaced_needed": [c for c in displaced if needed(c)],
               "needed_in_actual_context": any(needed(c) for c in (actual or [])),
               "needed_in_clean_context": any(needed(c) for c in (clean or []))}
        rows.append(row)

    # ---- share of header-only chunks per source across the whole index
    per_source: dict[str, Counter] = defaultdict(Counter)
    for c in chunks:
        kind = source_label(infer_source_type(c.document_id, c.source_tier))
        words = content_word_count(c.text)
        per_source[kind]["chunks"] += 1
        per_source[kind]["header_only"] += words == 0
        per_source[kind]["under_12"] += words < 12
    total = len(chunks)

    def summarise(subset: list[dict]) -> dict:
        n = len(subset)
        ctx = [r for r in subset if r["header_in_final_context"]]
        return {"questions": n,
                "with_header_in_top20": sum(1 for r in subset if r["header_in_top20"]),
                "header_chunks_in_top20": sum(len(r["header_in_top20"]) for r in subset),
                "with_header_in_final_context": len(ctx),
                "header_chunks_in_final_context": sum(len(r["header_in_final_context"]) for r in subset),
                "share_with_header_in_final_context": round(len(ctx) / n, 4) if n else None,
                "displaced_a_content_chunk": sum(1 for r in subset if r["displaced_content_chunks"]),
                "displaced_a_needed_chunk": sum(1 for r in subset if r["displaced_needed"]),
                "needed_missing_from_actual_but_present_when_headers_removed":
                    sum(1 for r in subset if not r["needed_in_actual_context"] and r["needed_in_clean_context"]),
                "gate_refused": sum(1 for r in subset if r["gate_refused"])}

    out = {"index_version": pipeline.index_version, "chunks_total": total,
           "header_only_total": sum(v["header_only"] for v in per_source.values()),
           "under_12_total": sum(v["under_12"] for v in per_source.values()),
           "per_source": {k: dict(v) for k, v in sorted(per_source.items())},
           "battery": summarise([r for r in rows if r["set"] == "battery"]),
           "label_states": summarise([r for r in rows if r["set"] == "label_states"]),
           "all": summarise(rows), "rows": rows}
    (ROOT / "evaluation/results/header_chunks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for key in ("battery", "label_states", "all"):
        print(key, json.dumps(out[key]))
    print("chunks", total, "header-only", out["header_only_total"], "under 12", out["under_12_total"])
    for k, v in out["per_source"].items():
        print(f"  {k:28s} {v['chunks']:6d} chunks  header-only {v['header_only']:5d} ({v['header_only'] / v['chunks']:.1%})  under-12 {v['under_12']:5d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
