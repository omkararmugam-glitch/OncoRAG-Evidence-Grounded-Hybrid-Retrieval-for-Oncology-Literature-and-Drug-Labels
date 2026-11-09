"""
One definition of `index_version`.

WHY THIS MODULE EXISTS. There were two, and they disagreed.

`RAGPipeline.index_version` hashes the ingestion manifest plus the chunk count
and embedding model, and that string is stamped on every API response and
included in every answer-cache key. `VectorStore.version`, added later for the
pluggable backend, hashed the chunk ids instead. Both were correct functions
of the same corpus and they returned different strings
(`5ebca85c362e1f9a` and `e93fcfb6564a610d`), so the Postgres projection was
keyed on one while the dashboard displayed the other. Nothing would have
errored; the Corpus page would simply have described a version the API never
mentions, and a cache invalidation keyed on "the active version changed" would
compare two values that are never equal.

`index_version` is an identity, and an identity with two spellings is not one.
This is the single spelling. Both call sites delegate here.

WHAT IT IS A FUNCTION OF, and why each part is in it:

  - every document id in the ingestion manifest, with its recorded state, so
    adding, removing or re-fetching a document changes the version;
  - the chunk count, so a re-chunk with the same documents changes it;
  - the embedding model name, because the same text under a different encoder
    produces vectors that cannot be compared with the old ones, and a cached
    answer from before the switch would be answering about a different space.

It is NOT a function of which vector backend is serving. Two backends over one
corpus describe one corpus; a version that differed by backend would
invalidate every cached answer on a switch and would turn `index_version` into
"which store am I using", which no consumer of it asks.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .config import CONFIG, Config
from .logging_config import get_logger

logger = get_logger(__name__)

UNKNOWN = "unknown"


def compute_index_version(chunk_count: int, config: Config = CONFIG) -> str:
    """The 16-character index version for the corpus currently on disk.

    Returns `"unknown"` rather than raising or guessing if the manifest cannot
    be read. The cache treats that as its own key space, so a missing manifest
    degrades to "no sharing between restarts" rather than to wrong answers.
    """
    try:
        manifest = json.loads(Path(config.manifest_path).read_text(encoding="utf-8"))
        documents = manifest.get("documents", {})
        digest = hashlib.sha256()
        for document_id in sorted(documents):
            digest.update(document_id.encode("utf-8"))
            digest.update(b"\x00")
            digest.update(str(documents[document_id]).encode("utf-8"))
            digest.update(b"\x00")
        digest.update(str(chunk_count).encode("utf-8"))
        digest.update(config.embedding_model.encode("utf-8"))
        return digest.hexdigest()[:16]
    except Exception:  # noqa: BLE001
        logger.warning("Could not compute index_version; reporting %r.", UNKNOWN)
        return UNKNOWN
