"""Exact search without FAISS, for a machine where its DLL is blocked from loading.

The index is IndexFlatIP, so exact inner product over the SAME stored vectors gives the same ranking. The file
is a short header followed by the raw float32 vectors, which numpy reads directly; no FAISS code is loaded.
Check with `python scripts/check_numpy_parity.py`, which compares against retrieval traces FAISS produced.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from src.bm25_index import BM25Index
from src.chunking import Chunk
from src.config import CONFIG, Config
from src.hybrid_retrieval import HybridRetriever
from src.vector_index import VectorIndex


class FlatIP:
    def __init__(self, vectors: np.ndarray):
        self.vectors, self.ntotal = vectors, len(vectors)

    def search(self, queries: np.ndarray, k: int):
        scores = self.vectors @ queries[0]
        floor = np.partition(scores, -k)[-k]
        top = np.flatnonzero(scores >= floor)               # every tie at the boundary, not an arbitrary one
        top = top[np.lexsort((-top, -scores[top]))][:k]     # by score, then the later position first
        return scores[top][None, :], top[None, :]


def load_vector_index(config: Config = CONFIG) -> VectorIndex:
    payload = json.loads(Path(config.metadata_path).read_text(encoding="utf-8"))
    path = Path(config.faiss_index_path)
    n, dim = len(payload["chunks"]), int(payload["dimension"])
    header = os.path.getsize(path) - n * dim * 4
    if not 0 < header < 100:
        raise RuntimeError(f"{path} is not a flat index of {n} x {dim} float32 (header {header} bytes)")
    index = VectorIndex(config)
    index.index = FlatIP(np.fromfile(path, dtype=np.float32, offset=header).reshape(n, dim))
    index.chunks = [Chunk.from_dict(item) for item in payload["chunks"]]
    index.dimension = dim
    return index


def load_retriever(config: Config = CONFIG) -> HybridRetriever | None:
    """None when FAISS loads (the pipeline then does its normal load)."""
    try:
        import faiss  # noqa: F401

        return None
    except ImportError:
        return HybridRetriever(load_vector_index(config), BM25Index.load(config), config=config)
