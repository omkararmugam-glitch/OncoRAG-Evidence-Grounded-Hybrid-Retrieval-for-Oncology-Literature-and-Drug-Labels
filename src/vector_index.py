"""
FAISS dense vector index.

Two design points worth stating explicitly, because both are classic sources of
silent bugs:

1. INDEX TYPE: this uses `faiss.IndexFlatIP` (inner product), NOT
   `IndexFlatL2`. The embeddings from embeddings.py are L2-normalized, and for
   unit vectors the inner product IS the cosine similarity, on a clean [-1, 1]
   scale where higher is better. IndexFlatL2 on normalized vectors would still
   "work" - it would return results, in a *reversed* ordering convention where
   lower is better, and with squared-distance scores that are easy to
   accidentally treat as similarities. Since `d^2 = 2 - 2*cos` for unit vectors,
   the neighbour ordering happens to be equivalent, so the bug does not crash;
   it just quietly corrupts any score-based logic downstream. Using IP keeps the
   scores directly interpretable as cosine similarity.

2. METADATA ALIGNMENT: FAISS stores only float vectors and their integer
   positions. It has no idea what a "chunk" is. So a parallel Python list of
   chunk metadata is kept in index order - position i in FAISS is chunks[i] -
   and the two are always saved and loaded together. If they ever drift apart,
   every citation the system produces would point at the wrong document, so the
   loader verifies the lengths match and refuses to run if they do not.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .chunking import Chunk
from .config import CONFIG, Config
from .logging_config import get_logger

logger = get_logger(__name__)


class IndexNotBuiltError(FileNotFoundError):
    """Indexes are missing; build_index.py has not been run."""


class VectorIndex:
    """FAISS IndexFlatIP over unit-norm chunk embeddings, plus aligned metadata."""

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self.index = None                 # faiss.IndexFlatIP
        self.chunks: list[Chunk] = []     # aligned 1:1 with FAISS positions
        self.dimension: int | None = None

    # ------------------------------------------------------------------ build
    def build(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        import faiss

        if len(chunks) != vectors.shape[0]:
            raise ValueError(
                f"chunk/vector count mismatch: {len(chunks)} chunks vs "
                f"{vectors.shape[0]} vectors"
            )
        if vectors.dtype != np.float32:
            vectors = vectors.astype(np.float32)

        # Guard the invariant the index type depends on. If vectors are not
        # unit-norm, inner product is not cosine similarity and every score is
        # meaningless - better to fail loudly at build time.
        norms = np.linalg.norm(vectors, axis=1)
        if vectors.shape[0] and not np.allclose(norms, 1.0, atol=1e-3):
            raise ValueError(
                "Embeddings are not L2-normalized; IndexFlatIP requires unit "
                f"vectors. Norm range: [{norms.min():.4f}, {norms.max():.4f}]"
            )

        self.dimension = int(vectors.shape[1])
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(vectors)
        self.chunks = list(chunks)

    # ------------------------------------------------------------------ query
    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[Chunk, float]]:
        """Return the top_k (chunk, cosine_similarity) pairs, best first."""
        if self.index is None:
            raise RuntimeError("Vector index not built or loaded.")
        if self.index.ntotal == 0:
            return []

        if query_vector.ndim == 1:
            query_vector = query_vector.reshape(1, -1)
        query_vector = np.asarray(query_vector, dtype=np.float32)

        k = min(top_k, self.index.ntotal)
        scores, positions = self.index.search(query_vector, k)

        results: list[tuple[Chunk, float]] = []
        for position, score in zip(positions[0], scores[0]):
            # FAISS returns -1 for padding when fewer than k results exist.
            if position == -1:
                continue
            results.append((self.chunks[int(position)], float(score)))
        return results

    # ------------------------------------------------------------- save/ load
    def save(self) -> None:
        import faiss

        if self.index is None:
            raise RuntimeError("Nothing to save: index not built.")
        self.config.ensure_dirs()

        faiss.write_index(self.index, str(self.config.faiss_index_path))

        # The metadata list is written as JSON alongside the binary index. It is
        # human-inspectable on purpose - being able to open the file and read a
        # chunk is worth more than the few bytes pickle would save.
        payload = {
            "dimension": self.dimension,
            "count": len(self.chunks),
            "embedding_model": self.config.embedding_model,
            "chunks": [chunk.to_dict() for chunk in self.chunks],
        }
        Path(self.config.metadata_path).write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )

    @classmethod
    def load(cls, config: Config = CONFIG) -> "VectorIndex":
        import faiss

        index_path = Path(config.faiss_index_path)
        metadata_path = Path(config.metadata_path)
        if not index_path.exists() or not metadata_path.exists():
            missing = [
                str(p) for p in (index_path, metadata_path) if not p.exists()
            ]
            raise IndexNotBuiltError(
                "The FAISS index has not been built yet.\n"
                f"  Missing: {', '.join(missing)}\n"
                "  Fix: run  python scripts/build_index.py"
            )

        instance = cls(config)
        instance.index = faiss.read_index(str(index_path))

        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        instance.chunks = [Chunk.from_dict(item) for item in payload["chunks"]]
        instance.dimension = payload.get("dimension")

        # The alignment invariant, checked at load time.
        if instance.index.ntotal != len(instance.chunks):
            raise RuntimeError(
                f"Index/metadata are out of sync: FAISS holds "
                f"{instance.index.ntotal} vectors but metadata has "
                f"{len(instance.chunks)} chunks. Rebuild with build_index.py."
            )

        # An index built with a different encoder produces garbage similarities.
        stored_model = payload.get("embedding_model")
        if stored_model and stored_model != config.embedding_model:
            raise RuntimeError(
                f"Index was built with embedding model {stored_model!r} but the "
                f"current config uses {config.embedding_model!r}. Rebuild the index."
            )

        logger.info(
            "Loaded FAISS index: %d vectors, dim=%s, model=%s",
            instance.index.ntotal, instance.dimension, stored_model,
        )
        return instance

    def __len__(self) -> int:
        return len(self.chunks)
