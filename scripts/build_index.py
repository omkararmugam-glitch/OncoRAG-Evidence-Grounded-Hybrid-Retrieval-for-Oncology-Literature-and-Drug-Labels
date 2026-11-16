"""
Build the FAISS and BM25 indexes from data/documents/.

    python scripts/build_index.py
    python scripts/build_index.py --shard-size 4000
    python scripts/build_index.py --report evaluation/results/scale_build.json
    python scripts/build_index.py --no-per-document     # suppress the per-file table

Ingest -> chunk -> embed -> index -> save. Prints a summary of what was
ingested and what changed since the previous build.

WHAT CHANGED AT 4,000 DOCUMENTS
-------------------------------
Three things that were free at 24 documents stopped being free:

  EMBEDDING IS NOW CHECKPOINTED. Tens of thousands of chunks take minutes, and
  an interruption used to cost all of it. Vectors are written to disk every
  --shard-size chunks and a re-run resumes from there. The checkpoint is keyed
  to the model, the chunk count and a hash of the chunk ids, so it can never
  be reused across a corpus or a model it does not belong to. It is deleted
  only after the index is saved, so a crash between embedding and saving is
  also recoverable.

  THE PER-DOCUMENT TABLE IS SUMMARISED. Printing one line per document was the
  clearest possible output for 24 of them and is 4,000 lines of scrollback now.
  Above --per-document-limit documents the listing collapses to per-tier
  totals; --no-per-document suppresses it entirely.

  EVERY STAGE IS TIMED AND MEASURED. Ingest, chunk, embed, FAISS and BM25 each
  report wall time, resident memory and Python-side peak allocation, and the
  whole lot is written to a JSON report so the 24-document and 4,000-document
  builds can be compared as numbers rather than impressions.
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

# Allow `python scripts/build_index.py` to import the src package without
# needing the project to be pip-installed.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import argparse
import json
from collections import defaultdict

from src.bm25_index import BM25Index
from src.chunking import chunk_documents
from src.config import CONFIG, configure_stdout
from src.logging_config import setup_logging
from src.embeddings import get_embedding_model
from src.measure import StageTimer, rss_mb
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the FAISS and BM25 indexes")
    parser.add_argument(
        "--shard-size", type=int, default=4000,
        help="chunks embedded between checkpoint writes (default 4000)",
    )
    parser.add_argument(
        "--report", default="evaluation/results/scale_build.json",
        help="where to write the machine-readable build report",
    )
    parser.add_argument(
        "--per-document-limit", type=int, default=60,
        help="collapse the per-document table above this many documents "
             "(default 60)",
    )
    parser.add_argument(
        "--no-per-document", action="store_true",
        help="never print the per-document table",
    )
    parser.add_argument(
        "--keep-checkpoint", action="store_true",
        help="do not delete the embedding checkpoint after a successful build",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    overall_start = time.perf_counter()
    timer = StageTimer()
    rss_at_start = rss_mb()

    print(rule())
    print("  DomainRAG - Index Builder")
    print(rule())
    print(CONFIG.describe())
    print(f"  embed shard size  : {args.shard_size} chunks per checkpoint")
    print()

    CONFIG.ensure_dirs()

    # ---------------------------------------------------------- 1. Ingestion
    print(rule("-"))
    print("  STEP 1/4  Ingesting documents")
    print(rule("-"))
    with timer("1. ingest") as stage:
        documents = load_documents(CONFIG)
        stage.detail["documents"] = len(documents)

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

    show_documents = (
        not args.no_per_document and len(documents) <= args.per_document_limit
    )
    if show_documents:
        print(f"\n  {'DOCUMENT':<42} {'TIER':<20} {'WORDS':>6}  HASH")
        print(f"  {'-' * 42} {'-' * 20} {'-' * 6}  {'-' * 10}")
        for doc in documents:
            print(
                f"  {doc.document_id:<42} {doc.source_tier:<20} "
                f"{doc.word_count:>6}  {doc.content_hash[:10]}"
            )
    else:
        words_by_tier: dict[str, int] = defaultdict(int)
        for doc in documents:
            words_by_tier[doc.source_tier] += doc.word_count
        print(f"\n  {len(documents)} documents - per-document listing suppressed "
              f"(limit {args.per_document_limit}).")
        print(f"\n  {'TIER':<24} {'DOCUMENTS':>10} {'WORDS':>12} {'MEAN WORDS':>11}")
        print(f"  {'-' * 24} {'-' * 10} {'-' * 12} {'-' * 11}")
        for tier in sorted(tier_counts):
            count = tier_counts[tier]
            print(f"  {tier:<24} {count:>10,} {words_by_tier[tier]:>12,} "
                  f"{words_by_tier[tier] // max(count, 1):>11,}")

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
    with timer("2. chunk") as stage:
        chunks = chunk_documents(documents, CONFIG)
        stage.detail["chunks"] = len(chunks)
    chunk_seconds = timer.stages[-1].seconds

    if not chunks:
        print("\n  ERROR: chunking produced 0 chunks. Are the documents empty?")
        return 1

    # ------------------------------------------------------------ quality gate
    # Run BEFORE the embedding step: a corpus with mojibake, boilerplate above
    # its limit, a lost superscript or a word the raw text does not contain must
    # not cost a 25-minute index build to find out. There is no bypass flag:
    # fix the cleaner or, for a defect that comes from the source, add a reviewed
    # entry with its reason to docs/quality/accepted_source_defects.json.
    from src.corpus_lint import Corpus as _LintCorpus
    from src.quality_gate import run_gate

    print()
    print(rule("-"))
    print("  QUALITY GATE  (corpus_lint over every indexed document)")
    print(rule("-"))
    gate = run_gate(_LintCorpus.load(with_chunks=False))
    gate_summary = gate.summary()
    print(gate_summary)
    if not gate.passed:
        print("\n  BUILD STOPPED: the corpus failed the quality gate. Nothing was embedded or saved.")
        return 3

    per_doc = Counter(chunk.document_id for chunk in chunks)
    token_counts = [chunk.token_count for chunk in chunks]

    print(f"\n  Chunks created: {len(chunks)}  (in {chunk_seconds:.2f}s)")
    print(
        f"  Tokens per chunk: min {min(token_counts)}, "
        f"max {max(token_counts)}, "
        f"mean {sum(token_counts) / len(token_counts):.1f}  "
        f"(target {CONFIG.chunk_size_tokens}, overlap {CONFIG.chunk_overlap_tokens})"
    )
    if show_documents:
        print(f"\n  {'DOCUMENT':<42} {'CHUNKS':>6}")
        print(f"  {'-' * 42} {'-' * 6}")
        for doc in documents:
            print(f"  {doc.document_id:<42} {per_doc[doc.document_id]:>6}")
    else:
        chunks_by_tier: dict[str, int] = defaultdict(int)
        for chunk in chunks:
            chunks_by_tier[chunk.source_tier] += 1
        print(f"\n  {'TIER':<24} {'CHUNKS':>10} {'CHUNKS/DOC':>11}")
        print(f"  {'-' * 24} {'-' * 10} {'-' * 11}")
        for tier in sorted(chunks_by_tier):
            print(f"  {tier:<24} {chunks_by_tier[tier]:>10,} "
                  f"{chunks_by_tier[tier] / max(tier_counts[tier], 1):>11.1f}")

    sections = sorted({(c.document_id, c.section) for c in chunks})
    print(f"\n  Distinct sections captured: {len(sections)}")

    # --------------------------------------------------------- 3. Embeddings
    print()
    print(rule("-"))
    print("  STEP 3/4  Embedding + FAISS index (IndexFlatIP, cosine)")
    print(rule("-"))
    model = get_embedding_model(CONFIG)
    checkpoint = CONFIG.index_dir / "embedding_checkpoint.npy"

    def report_progress(done: int, total: int) -> None:
        print(f"    checkpoint: {done:,}/{total:,} chunks embedded "
              f"({100 * done / total:.0f}%)")

    with timer("3. embed") as stage:
        # Embed the contextually-prefixed text (title + section + body), not
        # the bare body - see Chunk.indexed_text.
        vectors = model.encode_checkpointed(
            [chunk.for_indexing() for chunk in chunks],
            checkpoint_path=checkpoint,
            chunk_ids=[chunk.chunk_id for chunk in chunks],
            shard_size=args.shard_size,
            show_progress=True,
            on_progress=report_progress,
        )
        stage.detail["vectors"] = int(vectors.shape[0])
        stage.detail["dimension"] = int(vectors.shape[1])
        stage.detail["chunks_per_second"] = round(
            vectors.shape[0] / max(time.perf_counter() - overall_start, 1e-9), 1
        )
    embed_seconds = timer.stages[-1].seconds
    timer.stages[-1].detail["chunks_per_second"] = round(
        vectors.shape[0] / max(embed_seconds, 1e-9), 1
    )

    print(
        f"\n  Embedded {vectors.shape[0]} chunks -> "
        f"{vectors.shape[1]}-dim vectors in {embed_seconds:.2f}s"
    )

    with timer("4. faiss index") as stage:
        vector_index = VectorIndex(CONFIG)
        vector_index.build(chunks, vectors)   # raises if vectors are not unit-norm
        vector_index.save()
        stage.detail["dimension"] = vector_index.dimension
    print(f"  FAISS index saved   : {CONFIG.faiss_index_path}")
    print(f"  Chunk metadata saved: {CONFIG.metadata_path}")

    # --------------------------------------------------------------- 4. BM25
    print()
    print(rule("-"))
    print("  STEP 4/4  BM25 keyword index")
    print(rule("-"))
    with timer("5. bm25 index") as stage:
        bm25_index = BM25Index(CONFIG)
        bm25_index.build(chunks)
        bm25_index.save()
        stage.detail["documents"] = len(bm25_index)
    bm25_seconds = timer.stages[-1].seconds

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
    print(gate_summary)       # the one-page quality summary, last thing on screen

    # ------------------------------------------------------ scale measurement
    def size_mb(path) -> float:
        try:
            return Path(path).stat().st_size / (1024 * 1024)
        except OSError:
            return 0.0

    artefacts = {
        "faiss_index_mb": round(size_mb(CONFIG.faiss_index_path), 2),
        "chunk_metadata_mb": round(size_mb(CONFIG.metadata_path), 2),
        "bm25_pickle_mb": round(size_mb(CONFIG.bm25_path), 2),
        "manifest_mb": round(size_mb(CONFIG.manifest_path), 2),
    }
    vocabulary_size = len(vocabulary)
    chunks_by_tier_out: dict[str, int] = defaultdict(int)
    docs_by_tier_out: dict[str, int] = defaultdict(int)
    for chunk in chunks:
        chunks_by_tier_out[chunk.source_tier] += 1
    for doc in documents:
        docs_by_tier_out[doc.source_tier] += 1

    print()
    print(rule("-"))
    print("  SCALE MEASUREMENT (per stage)")
    print(rule("-"))
    print(timer.table())
    print()
    print(f"  {'ARTEFACT':<24} {'SIZE':>10}")
    print(f"  {'-' * 24} {'-' * 10}")
    for name, value in artefacts.items():
        print(f"  {name:<24} {value:>9.2f}M")
    print(f"  {'bm25 vocabulary':<24} {vocabulary_size:>10,}")
    print(f"  {'rss at start':<24} {rss_at_start:>9.0f}M")
    print(f"  {'rss at end':<24} {rss_mb():>9.0f}M")

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "documents": len(documents),
        "chunks": len(chunks),
        "documents_by_tier": dict(sorted(docs_by_tier_out.items())),
        "chunks_by_tier": dict(sorted(chunks_by_tier_out.items())),
        "tokens_per_chunk": {
            "min": min(token_counts), "max": max(token_counts),
            "mean": round(sum(token_counts) / len(token_counts), 1),
        },
        "embedding_model": CONFIG.embedding_model,
        "dimension": vector_index.dimension,
        "chunk_size_tokens": CONFIG.chunk_size_tokens,
        "chunk_overlap_tokens": CONFIG.chunk_overlap_tokens,
        "shard_size": args.shard_size,
        "stages": timer.to_list(),
        "total_seconds": round(time.perf_counter() - overall_start, 2),
        "artefact_sizes": artefacts,
        "bm25_vocabulary": vocabulary_size,
        "bm25_total_tokens": total_tokens,
        "rss_start_mb": round(rss_at_start, 1),
        "rss_end_mb": round(rss_mb(), 1),
    }
    report_path = Path(args.report)
    if not report_path.is_absolute():
        report_path = CONFIG.project_root / report_path
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"  Build report       : {report_path}")

    # The checkpoint is cleared only HERE - after the index and metadata are
    # on disk - so an interruption between embedding and saving still resumes.
    if not args.keep_checkpoint:
        model.clear_checkpoint(checkpoint)
    print()
    print("  Next:  python scripts/query.py       (interactive demo)")
    print("         python scripts/evaluate.py    (retrieval comparison table)")
    print(rule())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
