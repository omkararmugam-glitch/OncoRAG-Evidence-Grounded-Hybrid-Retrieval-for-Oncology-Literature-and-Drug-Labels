"""
BM25 sparse keyword index (rank-bm25).

BM25 is the lexical half of the hybrid. It is very good at exactly the thing
dense embeddings are weakest at: rare, precise tokens. A query containing
"eGFR", "875 mg" or "aliskiren" is matched by BM25 on the literal string, while
a bi-encoder may happily return a semantically "nearby" but factually wrong
passage.

Two implementation notes:

1. rank-bm25 has NO save/load of its own. The BM25Okapi object holds the
   document frequencies, the term frequency tables and the average document
   length, all computed at construction. Rebuilding it on every query start
   would be wasteful, so the object is pickled together with the tokenized
   corpus and the chunk ids.

2. TOKENIZATION MUST MATCH. BM25 scores a *tokenized* query against a
   *tokenized* corpus. If the corpus was built with one tokenizer and the query
   is tokenized differently at search time, terms simply fail to match and
   recall silently collapses. There is therefore exactly one tokenizer,
   `tokenize()`, used in both places, and its name is stored in the pickle so a
   mismatch is caught rather than suffered.
"""

from __future__ import annotations

import pickle
import re
from pathlib import Path

from .chunking import Chunk
from .config import CONFIG, Config
from .logging_config import get_logger
from .vector_index import IndexNotBuiltError

logger = get_logger(__name__)

TOKENIZER_VERSION = "simple_alphanumeric_v1"

# Keep digits and letters together so dosage tokens such as "875mg", "0.07" and
# "eGFR" survive tokenization instead of being shredded into noise.
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")

# A deliberately small stopword list. Aggressive stopword removal hurts on
# clinical text, where words like "not", "no" and "without" carry real meaning
# ("should NOT be used in..."), so only high-frequency function words go.
_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "been", "being", "as", "at", "by",
    "it", "its", "this", "that", "these", "those", "from", "into", "than",
    "then", "there", "their", "they", "you", "your", "we", "i", "do", "does",
}


def tokenize(text: str) -> list[str]:
    """The single tokenizer used at BOTH index-build time and query time.

    Lowercases, extracts alphanumeric tokens (keeping decimals intact), and
    drops a short list of function words. Do not call anything else on the BM25
    path - see the module docstring.
    """
    tokens = _TOKEN_RE.findall(text.lower())
    return [t for t in tokens if t not in _STOPWORDS]


class BM25Index:
    """Okapi BM25 over the same chunk set as the vector index."""

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self.bm25 = None
        self.chunks: list[Chunk] = []
        self.tokenized_corpus: list[list[str]] = []

    # ------------------------------------------------------------------ build
    def build(self, chunks: list[Chunk]) -> None:
        from rank_bm25 import BM25Okapi

        self.chunks = list(chunks)
        # Contextual prefixing: index the title+section-prefixed text so a
        # chunk is findable by its document identity, not only its body.
        self.tokenized_corpus = [tokenize(chunk.for_indexing()) for chunk in self.chunks]
        if not self.tokenized_corpus:
            raise ValueError("Cannot build a BM25 index over zero chunks.")
        self.bm25 = BM25Okapi(self.tokenized_corpus)

    # ------------------------------------------------------------------ query
    def search(self, query: str, top_k: int) -> list[tuple[Chunk, float]]:
        """Return the top_k (chunk, bm25_score) pairs, best first.

        Note the score scale: BM25 scores are unbounded positives whose
        magnitude depends on corpus statistics. They are NOT comparable with the
        cosine similarities from the vector index, which is precisely why fusion
        happens on ranks (see rrf.py) and not on raw scores.
        """
        if self.bm25 is None:
            raise RuntimeError("BM25 index not built or loaded.")

        query_tokens = tokenize(query)   # same tokenizer as build()
        if not query_tokens:
            return []

        scores = self.bm25.get_scores(query_tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        results: list[tuple[Chunk, float]] = []
        for position in ranked[:top_k]:
            score = float(scores[position])
            if score <= 0.0:
                continue  # no term overlap at all - not a candidate
            results.append((self.chunks[position], score))
        return results

    # ------------------------------------------------------------- save/ load
    def save(self) -> None:
        if self.bm25 is None:
            raise RuntimeError("Nothing to save: BM25 index not built.")
        self.config.ensure_dirs()

        payload = {
            "bm25": self.bm25,
            "tokenized_corpus": self.tokenized_corpus,
            # Chunks are stored as plain dicts so unpickling does not depend on
            # the dataclass definition staying byte-identical.
            "chunks": [chunk.to_dict() for chunk in self.chunks],
            "tokenizer_version": TOKENIZER_VERSION,
        }
        with open(self.config.bm25_path, "wb") as handle:
            pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)

    @classmethod
    def load(cls, config: Config = CONFIG) -> "BM25Index":
        path = Path(config.bm25_path)
        if not path.exists():
            raise IndexNotBuiltError(
                "The BM25 index has not been built yet.\n"
                f"  Missing: {path}\n"
                "  Fix: run  python scripts/build_index.py"
            )

        with open(path, "rb") as handle:
            payload = pickle.load(handle)

        stored_tokenizer = payload.get("tokenizer_version")
        if stored_tokenizer != TOKENIZER_VERSION:
            raise RuntimeError(
                f"BM25 index was built with tokenizer {stored_tokenizer!r} but "
                f"this code uses {TOKENIZER_VERSION!r}. Query-time tokens would "
                "not match indexed tokens. Rebuild the index."
            )

        instance = cls(config)
        instance.bm25 = payload["bm25"]
        instance.tokenized_corpus = payload["tokenized_corpus"]
        instance.chunks = [Chunk.from_dict(item) for item in payload["chunks"]]
        logger.info("Loaded BM25 index: %d chunks.", len(instance.chunks))
        return instance

    def __len__(self) -> int:
        return len(self.chunks)
