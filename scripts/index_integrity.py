"""
Part 3: chunk and index integrity.

Five questions, each of which can fail silently in a way no retrieval metric
would reveal:

  1. IS EVERY CHUNK'S TEXT ACTUALLY IN ITS DOCUMENT? A chunk is a quotation.
     If the text in the index is not a substring of the document it claims to
     come from, then the passage shown beside a citation is not what the
     document says - and the citation verifier downstream is checking the
     answer against something the corpus does not contain.

  2. DOES THE CHUNK'S METADATA MATCH ITS PARENT? `source_url`, `source_tier`
     and `title` are what a reader sees attached to a citation. A chunk
     carrying another document's URL is a mis-attribution, which is worse than
     a missing citation because it looks right.

  3. DO FAISS, BM25 AND THE METADATA LIST LINE UP 1:1? This is the failure the
     project has already been bitten by once, from the other direction: stale
     vectors are perfectly valid unit vectors, so nothing downstream can tell
     that position 4,808 holds the embedding of a different chunk. Checked by
     RE-EMBEDDING a random sample and comparing with the stored vector, and by
     re-tokenising BM25 document i from chunk i.

  4. DO CHUNK BOUNDARIES CUT THROUGH MEANING? A split between a number and its
     unit turns "50 mg" into a chunk ending in "50" and one beginning with
     "mg"; a split inside a hyphenated term or a gene name destroys both
     halves as search terms.

  5. IS THE PASSAGE SHOWN FOR CITATION [n] THE PASSAGE THE MODEL WAS GIVEN?
     Run against real questions, because this is a property of the pipeline's
     wiring and not of any single function.

Checks 1, 2 and 4 run over ALL chunks. Check 3 re-embeds a sample, because
re-embedding 85,153 chunks takes as long as building the index. Check 5 needs
retrieval and is run over the question set.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
INDEX_DIR = CONFIG.project_root / "data" / "indexes"

# A boundary that falls between a number and its unit, or inside a hyphenated
# or alphanumeric term. The unit list is the same one the fidelity audit uses,
# because the two checks must agree about what a unit is.
_UNIT = (
    r"mg/m2|mg/m²|mg/kg|mcg/kg|mg|mcg|µg|ug|ng|g|kg|mL|ml|L|"
    r"Gy|cGy|IU|mmol|mol|nM|µM|uM|mm|cm|"
    r"months?|weeks?|days?|years?|cycles?|fractions?|hours?"
)
_WHITESPACE_RE = re.compile(r"\s+")
# A markdown heading line, which the chunker keeps as `section` metadata
# instead of in the chunk body.
_HEADING_LINE_RE = re.compile(r"^#{1,6} .*$", re.MULTILINE)
_ENDS_WITH_NUMBER = re.compile(r"(?:^|\s)\d+(?:\.\d+)?\s*$")
_STARTS_WITH_UNIT = re.compile(r"^\s*(?:" + _UNIT + r")\b", re.IGNORECASE)
_ENDS_MID_TERM = re.compile(r"[A-Za-z0-9]-$|[A-Za-z]\d+-$")
_STARTS_MID_TERM = re.compile(r"^[a-z0-9]")


def load_metadata() -> dict:
    path = INDEX_DIR / "chunk_metadata.json"
    if not path.exists():
        raise SystemExit(f"no index metadata at {path}; run scripts/build_index.py")
    return json.loads(path.read_text(encoding="utf-8"))


def check_substring_and_metadata(chunks: list[dict], limit: int) -> dict:
    """Checks 1 and 2, over every chunk.

    Documents are read once each and held only while their chunks are being
    checked, because the corpus is 4,172 files and reading each one per chunk
    would be 85,153 reads.
    """
    by_document: dict[str, list[dict]] = {}
    for chunk in chunks:
        by_document.setdefault(chunk["document_id"], []).append(chunk)

    not_a_substring: list[dict] = []
    metadata_mismatch: list[dict] = []
    missing_document: list[str] = []
    checked = 0
    # Counted separately from the example lists. Deriving the count from the
    # list made it stop at --limit, so the report said "6" for a corpus of
    # 85,153 chunks and looked like a precise small number.
    not_a_substring_total = 0
    metadata_mismatch_total = 0
    missing_document_total = 0
    # The chunker's documented transforms, counted separately from a real
    # violation so the headline number means something. See the module
    # docstring for why a single "not a substring" count is useless here.
    whitespace_only_total = 0
    whitespace_in_table_total = 0
    heading_removed_total = 0
    table_examples: list[dict] = []

    for document_id, document_chunks in by_document.items():
        path = CONFIG.project_root / document_chunks[0]["doc_path"]
        if not path.exists():
            missing_document_total += 1
            if len(missing_document) < limit:
                missing_document.append(document_id)
            continue
        text = path.read_text(encoding="utf-8")
        flattened = _WHITESPACE_RE.sub(" ", text)
        headingless = _WHITESPACE_RE.sub(
            " ", _HEADING_LINE_RE.sub(" ", text)
        )
        # The document's own provenance line, for the metadata comparison.
        url = ""
        for line in text.splitlines():
            if line.strip().lower().startswith("> source:"):
                url = line.split(":", 1)[1].strip()
                break
        title = next((line[2:].strip() for line in text.splitlines()
                      if line.startswith("# ")), "")
        tier = path.parent.name

        for chunk in document_chunks:
            checked += 1
            if chunk["text"] not in text:
                collapsed = _WHITESPACE_RE.sub(" ", chunk["text"])
                in_table = "|" in chunk["text"]
                if collapsed in flattened:
                    # Recoverable by whitespace normalisation alone.
                    whitespace_only_total += 1
                    if in_table:
                        whitespace_in_table_total += 1
                        if len(table_examples) < limit:
                            table_examples.append({
                                "chunk_id": chunk["chunk_id"],
                                "head": chunk["text"][:140],
                            })
                elif collapsed in headingless:
                    # Recoverable once the headings the chunker keeps as
                    # metadata are removed from the document.
                    heading_removed_total += 1
                else:
                    not_a_substring_total += 1
                    if len(not_a_substring) < limit:
                        not_a_substring.append({
                            "chunk_id": chunk["chunk_id"],
                            "document": document_id,
                            "head": chunk["text"][:90],
                        })
            problems = []
            if chunk.get("source_url") and chunk["source_url"] != url:
                problems.append(f"source_url {chunk['source_url']!r} != {url!r}")
            if chunk.get("source_tier") != tier:
                problems.append(f"source_tier {chunk.get('source_tier')!r} != {tier!r}")
            if chunk.get("title") and chunk["title"] != title:
                problems.append("title differs from the document's H1")
            if not chunk["chunk_id"].startswith(document_id):
                problems.append("chunk_id is not prefixed by its document_id")
            if problems:
                metadata_mismatch_total += 1
                if len(metadata_mismatch) < limit:
                    metadata_mismatch.append({
                        "chunk_id": chunk["chunk_id"], "problems": problems,
                    })

    return {
        "chunks_checked": checked,
        "documents": len(by_document),
        "missing_documents_count": missing_document_total,
        "missing_documents": missing_document,
        "not_recoverable_count": not_a_substring_total,
        "not_recoverable": not_a_substring,
        "whitespace_normalised_count": whitespace_only_total,
        "whitespace_normalised_in_table_count": whitespace_in_table_total,
        "whitespace_normalised_in_table_examples": table_examples,
        "heading_removed_count": heading_removed_total,
        "metadata_mismatch_count": metadata_mismatch_total,
        "metadata_mismatch": metadata_mismatch,
    }


def check_boundaries(chunks: list[dict], limit: int) -> dict:
    """Check 4: boundaries that cut through meaning.

    Chunks are compared in `chunk_id` order within a document, because a
    boundary is a property of a PAIR of consecutive chunks and not of one.
    """
    by_document: dict[str, list[dict]] = {}
    for chunk in chunks:
        by_document.setdefault(chunk["document_id"], []).append(chunk)

    found: Counter[str] = Counter()
    examples: dict[str, list[dict]] = {}

    def record(kind: str, left: dict, right: dict) -> None:
        found[kind] += 1
        bucket = examples.setdefault(kind, [])
        if len(bucket) < limit:
            bucket.append({
                "left_chunk": left["chunk_id"],
                "left_tail": left["text"][-70:],
                "right_head": right["text"][:70],
            })

    for document_chunks in by_document.values():
        ordered = sorted(
            document_chunks,
            key=lambda c: int(c["chunk_id"].rsplit("::", 1)[-1])
            if c["chunk_id"].rsplit("::", 1)[-1].isdigit() else 0,
        )
        for left, right in zip(ordered, ordered[1:]):
            tail, head = left["text"], right["text"]
            if _ENDS_WITH_NUMBER.search(tail) and _STARTS_WITH_UNIT.match(head):
                record("number_split_from_unit", left, right)
            elif _ENDS_MID_TERM.search(tail.rstrip()) and _STARTS_MID_TERM.match(head.lstrip()):
                record("hyphenated_term_split", left, right)

    return {
        "counts": dict(found),
        "examples": examples,
        "boundaries_checked": sum(
            max(0, len(v) - 1) for v in by_document.values()
        ),
    }


def check_alignment(metadata: dict, sample: int, seed: int) -> dict:
    """Check 3: FAISS, BM25 and the metadata list describe the same chunk i.

    Re-embedding is the only test that can see a stale vector. A unit-norm
    assertion cannot: a vector belonging to a different chunk is still a unit
    vector, which is exactly how this class of bug survives.
    """
    import numpy as np

    report: dict = {"sample": sample}
    chunks = metadata["chunks"]

    try:
        import faiss
    except ImportError as exc:
        report["faiss"] = f"unavailable: {exc}"
        return report

    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    report["faiss_total"] = index.ntotal
    report["metadata_count"] = len(chunks)
    report["declared_count"] = metadata.get("count")
    report["counts_agree"] = (
        index.ntotal == len(chunks) == metadata.get("count")
    )
    if not report["counts_agree"]:
        return report

    rng = random.Random(seed)
    positions = sorted(rng.sample(range(len(chunks)), min(sample, len(chunks))))

    from src.embeddings import get_embedding_model

    # The BUILDER embeds `chunk.for_indexing()` - title + section + body - and
    # the metadata stores that string as `indexed_text`. Re-embedding the bare
    # body instead would report every vector as a mismatch, and the report
    # would be of my own mistake rather than of the index.
    texts = [chunks[position].get("indexed_text") or chunks[position]["text"]
             for position in positions]
    model = get_embedding_model()
    recomputed = np.asarray(model.encode(texts), dtype="float32")
    stored = np.vstack([index.reconstruct(position) for position in positions])

    similarity = np.einsum("ij,ij->i", recomputed, stored)
    report["cosine_min"] = float(similarity.min())
    report["cosine_mean"] = float(similarity.mean())
    report["mismatched"] = int((similarity < 0.999).sum())
    report["mismatched_positions"] = [
        {"position": positions[i], "chunk_id": chunks[positions[i]]["chunk_id"],
         "cosine": float(similarity[i])}
        for i in range(len(positions)) if similarity[i] < 0.999
    ][:20]
    report["stored_unit_norm_max_error"] = float(
        np.abs(np.linalg.norm(stored, axis=1) - 1.0).max()
    )

    # BM25: document i must tokenise from chunk i.
    try:
        from src.bm25_index import BM25Index, tokenize

        bm25 = BM25Index.load()
        corpus = bm25.tokenized_corpus
        report["bm25_size"] = len(corpus)
        report["bm25_size_agrees"] = len(corpus) == len(chunks)

        # Document i must tokenise from chunk i. A length check alone cannot
        # see a rotation or an off-by-one: both sides would still be 85,328
        # long while every row described a different chunk.
        wrong_tokens: list[int] = []
        wrong_ids: list[int] = []
        for position in positions:
            expected = tokenize(
                chunks[position].get("indexed_text") or chunks[position]["text"]
            )
            if list(corpus[position]) != list(expected):
                wrong_tokens.append(position)
            # And BM25's own chunk list must name the same chunk as the
            # metadata at that position.
            if position < len(bm25.chunks):
                if bm25.chunks[position].chunk_id != chunks[position]["chunk_id"]:
                    wrong_ids.append(position)
        report["bm25_mismatched"] = len(wrong_tokens)
        report["bm25_mismatched_positions"] = wrong_tokens[:20]
        report["bm25_chunk_id_mismatched"] = len(wrong_ids)
        report["bm25_chunk_id_mismatched_positions"] = wrong_ids[:20]
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        report["bm25"] = f"could not verify: {type(exc).__name__}: {exc}"

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=int, default=200,
                        help="chunks to re-embed for the alignment check")
    parser.add_argument("--seed", type=int, default=20261110)
    parser.add_argument("--limit", type=int, default=20,
                        help="examples kept per finding type")
    parser.add_argument("--skip-alignment", action="store_true",
                        help="skip the re-embedding check (it loads the model)")
    args = parser.parse_args()

    metadata = load_metadata()
    chunks = metadata["chunks"]
    print(f"chunks in metadata: {len(chunks):,}")

    report: dict = {
        "declared_count": metadata.get("count"),
        "dimension": metadata.get("dimension"),
        "embedding_model": metadata.get("embedding_model"),
    }

    print("1/3 chunk text and metadata ...", flush=True)
    report["substring_and_metadata"] = check_substring_and_metadata(chunks, args.limit)
    print("2/3 chunk boundaries ...", flush=True)
    report["boundaries"] = check_boundaries(chunks, args.limit)
    if args.skip_alignment:
        report["alignment"] = {"skipped": True}
    else:
        print("3/3 index alignment (re-embedding a sample) ...", flush=True)
        report["alignment"] = check_alignment(metadata, args.sample, args.seed)

    (RESULTS / "index_integrity.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    sm = report["substring_and_metadata"]
    print()
    print(f"  chunks checked        : {sm['chunks_checked']:,}")
    print(f"  documents             : {sm['documents']:,}")
    print(f"  not recoverable       : {sm['not_recoverable_count']:,}"
          "   <- the only category that is a violation")
    print(f"  whitespace normalised : {sm['whitespace_normalised_count']:,}"
          "   (documented: sentences rejoined with a space)")
    print(f"    of those, in a table: {sm['whitespace_normalised_in_table_count']:,}"
          "   <- ROW BOUNDARIES LOST")
    print(f"  heading removed       : {sm['heading_removed_count']:,}"
          "   (documented: headings live in metadata)")
    print(f"  metadata mismatches   : {sm['metadata_mismatch_count']:,}")
    print(f"  missing documents     : {sm['missing_documents_count']:,}")
    print(f"  boundary issues       : {report['boundaries']['counts']}")
    alignment = report["alignment"]
    if not alignment.get("skipped"):
        print(f"  counts agree          : {alignment.get('counts_agree')}")
        print(f"  re-embedded           : {alignment.get('sample')}")
        print(f"  cosine min / mean     : {alignment.get('cosine_min')} / "
              f"{alignment.get('cosine_mean')}")
        print(f"  vector mismatches     : {alignment.get('mismatched')}")
        print(f"  bm25 token mismatches : "
              f"{alignment.get('bm25_mismatched', alignment.get('bm25'))}")
        print(f"  bm25 chunk-id mismatch: "
              f"{alignment.get('bm25_chunk_id_mismatched', 'n/a')}")
        print(f"  bm25 size agrees      : {alignment.get('bm25_size_agrees')}")
    print()
    print(f"wrote {RESULTS / 'index_integrity.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
