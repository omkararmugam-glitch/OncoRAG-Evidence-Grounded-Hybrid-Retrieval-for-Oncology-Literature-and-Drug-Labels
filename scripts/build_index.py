"""
Build the FAISS and BM25 indexes from data/documents/.

    python scripts/build_index.py

Ingest -> chunk -> embed -> index -> save. Prints a summary of what was
ingested and what changed since the previous build.
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

# Allow `python scripts/build_index.py` to import the src package without
# needing the project to be pip-installed.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.bm25_index import BM25Index
from src.chunking import chunk_documents
from src.config import CONFIG, configure_stdout
from src.logging_config import setup_logging
from src.embeddings import get_embedding_model
from src.ingestion import (
    diff_against_manifest,
    load_documents,
    load_manifest,
    save_manifest,
)
from src.vector_index import VectorIndex

# Windows consoles default to cp1252 and cannot print the characters an LLM
# emits (superscripts, en dashes, curly quotes). Do this before any output.
configure_stdout()
# Console (stderr, LOG_LEVEL, default INFO) + rotating file in logs/.
LOG_PATH = setup_logging()


def rule(char: str = "=") -> str:
    return char * 74


def main() -> int:
    overall_start = time.perf_counter()

    print(rule())
    print("  DomainRAG - Index Builder")
    print(rule())
    print(CONFIG.describe())
    print()

    CONFIG.ensure_dirs()

    # ---------------------------------------------------------- 1. Ingestion
    print(rule("-"))
    print("  STEP 1/4  Ingesting documents")
    print(rule("-"))
    documents = load_documents(CONFIG)

    if not documents:
        print(f"\n  ERROR: no markdown documents found under {CONFIG.documents_dir}")
        print("  Add .md files to data/documents/<tier>/ and run again.")
        return 1

    previous = load_manifest(CONFIG)
    diff = diff_against_manifest(documents, previous)

    tier_counts = Counter(doc.source_tier for doc in documents)
    print(f"\n  Documents found: {len(documents)}")
    for tier, count in sorted(tier_counts.items()):
        print(f"    - {tier:<20} {count} document(s)")

    print(f"\n  {'DOCUMENT':<42} {'TIER':<20} {'WORDS':>6}  HASH")
    print(f"  {'-' * 42} {'-' * 20} {'-' * 6}  {'-' * 10}")
    for doc in documents:
        print(
            f"  {doc.document_id:<42} {doc.source_tier:<20} "
            f"{doc.word_count:>6}  {doc.content_hash[:10]}"
        )

    # Content-hash diff vs the last build. Dedupe is by SHA-256 of the file
    # text, so a renamed-but-identical file is 'unchanged' and an edited file
    # shows up as 'changed' even if its name did not move.
    if previous:
        print("\n  Change detection (SHA-256 of file content, not filename):")
        for label in ("new", "changed", "unchanged", "removed"):
            ids = diff[label]
            if ids:
                print(f"    {label:<10} {len(ids):>2}  {', '.join(ids)}")
    else:
        print("\n  No previous manifest found - this is a first build.")

    # ----------------------------------------------------------- 2. Chunking
    print()
    print(rule("-"))
    print("  STEP 2/4  Chunking (section-aware)")
    print(rule("-"))
    chunk_start = time.perf_counter()
    chunks = chunk_documents(documents, CONFIG)
    chunk_seconds = time.perf_counter() - chunk_start

    if not chunks:
        print("\n  ERROR: chunking produced 0 chunks. Are the documents empty?")
        return 1

    per_doc = Counter(chunk.document_id for chunk in chunks)
    token_counts = [chunk.token_count for chunk in chunks]

    print(f"\n  Chunks created: {len(chunks)}  (in {chunk_seconds:.2f}s)")
    print(
        f"  Tokens per chunk: min {min(token_counts)}, "
        f"max {max(token_counts)}, "
        f"mean {sum(token_counts) / len(token_counts):.1f}  "
        f"(target {CONFIG.chunk_size_tokens}, overlap {CONFIG.chunk_overlap_tokens})"
    )
    print(f"\n  {'DOCUMENT':<42} {'CHUNKS':>6}")
    print(f"  {'-' * 42} {'-' * 6}")
    for doc in documents:
        print(f"  {doc.document_id:<42} {per_doc[doc.document_id]:>6}")

    sections = sorted({(c.document_id, c.section) for c in chunks})
    print(f"\n  Distinct sections captured: {len(sections)}")

    # --------------------------------------------------------- 3. Embeddings
    print()
    print(rule("-"))
    print("  STEP 3/4  Embedding + FAISS index (IndexFlatIP, cosine)")
    print(rule("-"))
    model = get_embedding_model(CONFIG)
    embed_start = time.perf_counter()
    # Embed the contextually-prefixed text (title + section + body), not
    # the bare body - see Chunk.indexed_text.
    vectors = model.encode(
        [chunk.for_indexing() for chunk in chunks], show_progress=True
    )
    embed_seconds = time.perf_counter() - embed_start

    print(
        f"\n  Embedded {vectors.shape[0]} chunks -> "
        f"{vectors.shape[1]}-dim vectors in {embed_seconds:.2f}s"
    )

    vector_index = VectorIndex(CONFIG)
    vector_index.build(chunks, vectors)   # raises if vectors are not unit-norm
    vector_index.save()
    print(f"  FAISS index saved   : {CONFIG.faiss_index_path}")
    print(f"  Chunk metadata saved: {CONFIG.metadata_path}")

    # --------------------------------------------------------------- 4. BM25
    print()
    print(rule("-"))
    print("  STEP 4/4  BM25 keyword index")
    print(rule("-"))
    bm25_start = time.perf_counter()
    bm25_index = BM25Index(CONFIG)
    bm25_index.build(chunks)
    bm25_index.save()
    bm25_seconds = time.perf_counter() - bm25_start

    vocabulary = {token for document in bm25_index.tokenized_corpus for token in document}
    total_tokens = sum(len(d) for d in bm25_index.tokenized_corpus)
    print(f"\n  BM25 built over {len(bm25_index)} chunks in {bm25_seconds:.2f}s")
    print(f"  Vocabulary size    : {len(vocabulary)} unique tokens")
    print(f"  Total tokens       : {total_tokens}")
    print(f"  BM25 index saved   : {CONFIG.bm25_path}")

    save_manifest(documents, CONFIG)
    print(f"  Manifest saved     : {CONFIG.manifest_path}")

    # -------------------------------------------------------------- Summary
    print()
    print(rule())
    print("  BUILD COMPLETE")
    print(rule())
    print(f"  Documents ingested : {len(documents)}")
    for tier, count in sorted(tier_counts.items()):
        print(f"      {tier:<22} {count}")
    print(f"  Chunks created     : {len(chunks)}")
    print(f"  Vector dimension   : {vector_index.dimension}")
    print(f"  Total time         : {time.perf_counter() - overall_start:.2f}s")
    print()
    print("  Next:  python scripts/query.py       (interactive demo)")
    print("         python scripts/evaluate.py    (retrieval comparison table)")
    print(rule())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
