"""Stage A item 1: expansions for one question, retrieval-only (no generation call).

  python scripts/stage_a_item1.py "What does the label state about the contraindications of trastuzumab?"

The answer's cited chunks are the top-5 of the pipeline's own retrieval for the question (the
context the model would have been given); the "section" is the question's own topic. Every
shown passage prints its content-word count; every dropped one its reason.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src import explain as core  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402


def main() -> int:
    from service.repositories.corpus import CorpusRepository

    question = sys.argv[1]
    pipeline = RAGPipeline()
    pipeline.warm_up()
    retriever = pipeline.retriever
    corpus = CorpusRepository(chunks=retriever.vector_index.chunks,
                              manifest_dir=Path(CONFIG.project_root) / "data" / "manifests", index_dir=CONFIG.index_dir)
    lookup = lambda d: ({"url": r.source_url, "license": r.license, "source_type": r.source_type}  # noqa: E731
                        if (r := corpus.get_document(d)) else {})
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    first = retriever.retrieve(question, method=method, top_k=5)
    cited = {i.chunk.chunk_id for i in first}
    cited_info = [{"title": i.chunk.title, "section": i.chunk.section} for i in first]
    print("ANSWER'S CITED CHUNKS (retrieval-only stand-in):")
    for i in first:
        print(f"   {i.chunk.chunk_id[-60:]}  [{i.chunk.section}]")
    section_text = " ".join(f"{i.chunk.title} {i.chunk.section}" for i in first[:2]) + " " + question
    parts = core.topic_query(question=question, section_text=section_text, cited=cited_info)
    print("QUERY:", parts.query)
    for depth in ("medium", "large"):
        got = retriever.retrieve(parts.query, method=method, top_k=core.BUDGETS[depth]["top_k"])
        out = core.select_passages(
            got, depth=depth, question=question, section_text=section_text, exclude_chunk_ids=cited, lookup=lookup,
            answer_chunk_texts={c: corpus.get_chunk(c).text for c in cited if corpus.get_chunk(c)},
            section_chunks=corpus.section_chunks, query_parts=parts)
        print(f"\n=== {depth.upper()}: {len(out.passages)} shown, {len(out.dropped)} dropped, {len(out.withheld)} withheld")
        for p in out.passages:
            print(f"  SHOWN   {core.content_word_count(p.text):4d} content words  {p.label} {p.source_label:20s} [{p.section}] "
                  f"{p.document_id[:40]}{' [whole section]' if p.whole_section else ''}")
            print(f"            {p.text.replace(chr(10), ' ')[:110]}")
        for d in out.dropped:
            print(f"  DROPPED {d.reason_code:18s} {d.chunk_id[-50:]}  {d.reason[:90]}")
        for w in out.withheld:
            print(f"  WITHHELD {w.chunk_id[-50:]}  {w.reason[:90]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
