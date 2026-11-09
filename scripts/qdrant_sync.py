"""
Populate the Qdrant collection from the vectors already in the FAISS index.

    docker compose up -d qdrant
    python scripts/qdrant_sync.py --recreate

WHY IT READS THE VECTORS OUT OF FAISS INSTEAD OF RE-EMBEDDING.
Re-embedding 85,153 chunks takes 33 minutes and - more importantly - would
produce vectors from a second run of the encoder. Even with the same model
those are not guaranteed bit-identical across library versions or hardware,
and the parity test below is supposed to measure the difference between two
SEARCH implementations, not between two embedding runs. Reconstructing the
vectors from the FAISS index means both backends hold numerically identical
vectors, so any ranking difference is attributable to the index.

`IndexFlatIP` stores vectors verbatim, so `reconstruct_n` returns exactly what
was added. That is only true for a flat index; it would not be for a quantised
one, and this script checks the index type rather than assuming.

Qdrant is a read-side vector store. This script writes nothing anywhere else:
the markdown files remain the source of truth, `chunk_metadata.json` still
resolves a point id to a chunk, and Postgres still holds the telemetry.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import CONFIG  # noqa: E402
from src.vector_index import VectorIndex  # noqa: E402
from src.vector_store import QdrantStore, load_provenance  # noqa: E402


def reconstruct_vectors(index: VectorIndex) -> np.ndarray:
    """Pull the stored vectors back out of the flat index."""
    import faiss

    native = index.index
    if native is None:
        raise RuntimeError("FAISS index is not loaded")

    # Only a flat index returns its inputs verbatim. Anything else (IVF, PQ,
    # HNSW with a quantiser) reconstructs an APPROXIMATION, which would make
    # the parity comparison measure quantisation error instead of search.
    if not isinstance(native, faiss.IndexFlat | faiss.IndexFlatIP):
        raise RuntimeError(
            f"Expected a flat FAISS index so the vectors can be reconstructed "
            f"exactly, found {type(native).__name__}. Re-embed instead, and "
            "note in the parity report that the two backends hold vectors "
            "from different encoder runs."
        )

    total = native.ntotal
    vectors = native.reconstruct_n(0, total)
    vectors = np.asarray(vectors, dtype=np.float32).reshape(total, -1)

    norms = np.linalg.norm(vectors, axis=1)
    if not np.allclose(norms, 1.0, atol=1e-3):
        raise RuntimeError(
            "Reconstructed vectors are not unit-norm, so inner product is not "
            f"cosine similarity. Norm range [{norms.min():.4f}, {norms.max():.4f}]"
        )
    return vectors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recreate", action="store_true",
                        help="Delete and rebuild the collection.")
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--collection", default=None)
    parser.add_argument("--url", default=None)
    parser.add_argument("--limit", type=int, default=None,
                        help="Sync only the first N chunks (for a smoke test).")
    args = parser.parse_args()

    print("=" * 96)
    print("  Qdrant sync")
    print("=" * 96)

    index = VectorIndex.load(CONFIG)
    vectors = reconstruct_vectors(index)
    chunks = index.chunks
    if args.limit:
        chunks = chunks[: args.limit]
        vectors = vectors[: args.limit]

    provenance = load_provenance(CONFIG)
    print(f"  chunks        : {len(chunks):,}")
    print(f"  dimension     : {vectors.shape[1]}")
    print(f"  provenance    : {len(provenance):,} documents with a manifest row")
    print(f"  collection    : {args.collection or CONFIG.qdrant_collection}")
    print(f"  url           : {args.url or CONFIG.qdrant_url}")
    print("-" * 96)

    store = QdrantStore(
        chunks, CONFIG, url=args.url, collection=args.collection, provenance=provenance
    )
    started = time.perf_counter()
    store.add(
        chunks,
        vectors,
        batch_size=args.batch_size,
        recreate=args.recreate,
        progress=True,
        provenance=provenance,
    )
    elapsed = time.perf_counter() - started

    # Wait for optimisation before counting or probing: both would otherwise
    # read a collection that is still merging segments.
    status = store.wait_until_ready()
    remote = store.count()
    print("-" * 96)
    print(f"  collection    : status {status}")
    print(f"  upserted      : {remote:,} points in {elapsed:,.1f}s "
          f"({len(chunks) / elapsed:,.0f}/s)")
    print(f"  store version : {store.version}")

    if remote != len(chunks):
        print(f"  MISMATCH: collection holds {remote:,}, expected {len(chunks):,}")
        return 1

    # One real query, so the script does not report success on a collection
    # that cannot answer. The payload cross-check in QdrantStore.search fires
    # here, which is where a collection built against a different index is
    # caught.
    probe = vectors[0]
    hits = store.search(probe, 3)
    print("-" * 96)
    print("  probe (the first chunk's own vector; hit 1 should be that chunk):")
    for hit in hits:
        print(f"    {hit.score:+.4f}  pos={hit.position:<7d} {hit.chunk.chunk_id}")
    if not hits or hits[0].chunk.chunk_id != chunks[0].chunk_id:
        print("  PROBE FAILED: a vector did not retrieve its own chunk first.")
        return 1
    print("=" * 96)
    print("  OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
