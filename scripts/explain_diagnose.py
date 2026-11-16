"""Compare the OLD and the NEW expansion on ONE question, section by section.

  python scripts/explain_diagnose.py "What does the label state for trastuzumab?"

Runs the real pipeline for the question (one model call, retried while the free tier
returns 503), then for every answer section and both depths prints

  * the query the pre-fix code built (reproduced below from its git history) and the
    passages it would have shown, with how many content words each holds;
  * the query the new code builds from the section's own evidence, every retrieved
    chunk with its score and what became of it, and the passages now shown.

Read-only. Used for the "before / after" report of task 44 (items 1 and 2).
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src import explain as core  # noqa: E402
from src.clinical_factors import extract_factors  # noqa: E402
from src.config import CONFIG  # noqa: E402
from src.context_builder import deduplicate  # noqa: E402
from src.pipeline import RAGPipeline  # noqa: E402

LEGACY_BUDGETS = {"medium": (4, 3200), "large": (10, 12000)}


def legacy_query(question: str, section_text: str) -> str:
    """The pre-fix query: the user's question plus the section's first two sentences."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", core.strip_citations(section_text)) if s.strip()]
    lead = re.sub(r"^[#\-*\s]+", "", " ".join(sentences[:2]))
    return f"{question.strip()} {lead}".strip()[:900]


def legacy_select(retrieved: list, depth: str, question: str, section_text: str, cited: set[str]) -> list:
    """The pre-fix selection: tier order, gate, scope, budget. No content or duplicate rule."""
    floor = CONFIG.pool_floor
    retrieved, _ = deduplicate(retrieved, CONFIG.dedupe_threshold)
    factors = extract_factors(f"{question} {core.strip_citations(section_text)}")
    max_passages, max_chars = LEGACY_BUDGETS[depth]
    chosen, used = [], 0
    preferred = core.PREFERRED_TIERS[depth]
    for item in sorted(retrieved, key=lambda i: 0 if i.chunk.source_tier in preferred else 1):
        c = item.chunk
        if c.chunk_id in cited or float(getattr(item, "rerank_score", 0) or 0) < floor:
            continue
        if core._scope_conflict(factors, c.text):
            continue
        if len(chosen) >= max_passages:
            break
        if chosen and used + len(c.text) > max_chars:
            continue
        chosen.append(item)
        used += len(c.text)
    return chosen


def main() -> int:
    from service.repositories.corpus import CorpusRepository

    question = sys.argv[1]
    pipeline = RAGPipeline()
    pipeline.warm_up()
    for attempt in range(8):                       # the free tier returns 503 under load
        answer = pipeline.answer(question)
        if answer.answer and answer.generated:
            break
        print(f"  (no answer, attempt {attempt + 1}; waiting 25 s)", flush=True)
        time.sleep(25)
    text = answer.answer or ""
    blocks = list(answer.context.blocks) if answer.context else []
    by_number = {b.number: b for b in blocks}
    cited = {b.chunk_id for b in blocks}
    retriever = pipeline.retriever
    corpus = CorpusRepository(chunks=retriever.vector_index.chunks,
                              manifest_dir=Path(CONFIG.project_root) / "data" / "manifests", index_dir=CONFIG.index_dir)
    lookup = lambda d: ({"url": r.source_url, "license": r.license, "source_type": r.source_type}  # noqa: E731
                        if (r := corpus.get_document(d)) else {})
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    print("ANSWER SECTIONS:", re.findall(r"^## (.+)$", text, flags=re.M))
    for part in re.split(r"^(?=## )", text, flags=re.M):
        m = re.match(r"## (.+)", part)
        if not m or re.match(r"(?i)sources?\s*$", m.group(1).strip()) or len(part) < 150:
            continue
        section_ids = [by_number[n].chunk_id for n in dict.fromkeys(int(x) for x in re.findall(r"\[(\d+)\]", part)) if n in by_number]
        cited_info = [{"title": by_number[int(n)].title, "section": by_number[int(n)].section}
                      for n in dict.fromkeys(re.findall(r"\[(\d+)\]", part)) if int(n) in by_number]
        parts = core.topic_query(question=question, section_text=part, cited=cited_info)
        for depth in ("medium", "large"):
            top_k = core.BUDGETS[depth]["top_k"]
            old_q = legacy_query(question, part)
            old_got = retriever.retrieve(old_q, method=method, top_k=top_k)
            old = legacy_select(old_got, depth, question, part, cited)
            new_got = retriever.retrieve(parts.query, method=method, top_k=top_k) if parts.query else []
            out = core.select_passages(
                new_got, depth=depth, question=question, section_text=part, exclude_chunk_ids=cited, lookup=lookup,
                answer_chunk_texts={c: corpus.get_chunk(c).text for c in cited if corpus.get_chunk(c)},
                section_chunks=corpus.section_chunks, query_parts=parts)
            print(f"\n=== {m.group(1).strip()} / {depth}")
            print(f"BEFORE query: {old_q[:230]}")
            for r in old:
                c = r.chunk
                print(f"   shown  {core.content_word_count(c.text):4d} content words  {c.chunk_id[-50:]}  {re.sub(chr(10), ' ', c.text)[:70]}")
            print(f"   -> {len(old)} shown, {sum(1 for r in old if core.content_word_count(r.chunk.text) < core.MIN_CONTENT_WORDS)} with fewer than 12 content words")
            print(f"AFTER  query: {parts.query[:230]}")
            for p in out.passages:
                print(f"   shown  {core.content_word_count(p.text):4d} content words  {p.label} {p.source_label:18s} {p.chunk_id[-46:]}{' [whole section]' if p.whole_section else ''}")
            for d in out.dropped:
                print(f"   dropped {d.reason_code:18s} {d.chunk_id[-46:]}")
            print(f"   withheld: {[w.chunk_id[-30:] for w in out.withheld]}  no_more_detail={out.no_more_detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
