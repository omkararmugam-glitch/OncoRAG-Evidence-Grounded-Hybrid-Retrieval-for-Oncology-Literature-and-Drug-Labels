"""
Pluggable dense-vector backend. FAISS stays the default.

WHAT THIS MODULE IS, AND WHAT IT DELIBERATELY IS NOT
----------------------------------------------------
It is a seam at exactly one place: "given a query vector and a k, return the
k nearest chunks with their cosine similarities". That is the whole contract.
BM25, Reciprocal Rank Fusion, cross-encoder reranking and both relevance
gates sit entirely above this seam and are not touched by it; fusion stays in
`src/rrf.py`, where it was.

It is NOT an abstraction over "the index". The chunk metadata is not behind
this interface, and neither backend owns it: `chunk_metadata.json` remains the
source of truth for what a chunk says, and both stores map their own result
identifiers back to the same in-memory `Chunk` list. That is a deliberate
constraint from the brief - Qdrant is a read-side vector store only - and it
is also what makes the parity test meaningful, because both backends are
compared on the same chunk objects rather than on two copies of the metadata
that could drift.

WHY POSITION IS THE POINT ID
----------------------------
`FaissFlatStore` returns FAISS positions and looks up `chunks[position]`.
`QdrantStore` uses that same position as the Qdrant point id, and ALSO stores
`chunk_id` in the payload as the brief requires. Two consequences, both
wanted:

  - the mapping from a search result back to a chunk is identical in both
    backends, so a parity difference can only come from the search itself and
    never from the lookup;
  - the payload's `chunk_id` is a cross-check rather than the mechanism. The
    Qdrant store asserts that the payload's chunk_id matches the chunk the
    position resolves to, so a collection built against a different index is
    detected on the first query instead of silently returning the wrong
    documents - which is the same class of bug as the FAISS/metadata
    alignment check in `vector_index.py`, and it has bitten this project
    before in the PDQ cache-key incident.

FILTERING
---------
`search(..., filter=...)` is part of the interface because Qdrant supports
payload filtering natively and it is the main reason one would reach for it.
FAISS flat cannot filter, so `FaissFlatStore` implements it by over-fetching
and discarding - which is honest but has a failure mode stated in its
docstring. Nothing in the pipeline passes a filter today; the parameter exists
so a filtered path cannot be added later by reaching around this interface.
"""

from __future__ import annotations

import contextlib
import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .chunking import Chunk
from .config import CONFIG, Config
from .logging_config import get_logger
from .vector_index import IndexNotBuiltError, VectorIndex

logger = get_logger(__name__)

# How many extra candidates FaissFlatStore fetches per requested result when a
# filter is supplied. 8x is enough that a filter matching an eighth of the
# corpus still returns a full page; beyond that the store says so rather than
# silently returning short.
_FILTER_OVERFETCH = 8


@dataclass(frozen=True)
class VectorHit:
    """One search result.

    `score` is cosine similarity in [-1, 1] for both backends: FAISS because
    the index is `IndexFlatIP` over unit vectors, Qdrant because the
    collection is created with `Cosine` distance. Anything that changed either
    of those would make the scores incomparable, so both stores assert it.
    """

    chunk: Chunk
    score: float
    position: int


class VectorStore(ABC):
    """The seam. Four operations, no more."""

    name: str = "abstract"

    @abstractmethod
    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        """Populate the store. Build-time only; never called while serving."""

    @abstractmethod
    def search(
        self,
        query_vec: np.ndarray,
        k: int,
        filter: dict[str, Any] | None = None,
    ) -> list[VectorHit]:
        """The k nearest chunks, best first."""

    @abstractmethod
    def count(self) -> int:
        """Number of vectors held."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Identity of what is loaded, for stamping responses and cache keys.

        Must change when the vectors change and must NOT change when only the
        backend changes - two backends over the same corpus describe the same
        corpus, and a version that disagreed would invalidate the answer cache
        on every backend switch for no reason.
        """

    # ------------------------------------------------------------------ shims
    # `HybridRetriever` was written against `VectorIndex` and calls
    # `search(vec, k) -> list[(chunk, score)]` and `len(store)`. Both shims are
    # here so that retrieval code does not change shape when the backend does.
    def search_pairs(self, query_vec: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        return [(hit.chunk, hit.score) for hit in self.search(query_vec, k)]

    def __len__(self) -> int:
        return self.count()


class FaissFlatStore(VectorStore):
    """The existing FAISS IndexFlatIP path, behaviour unchanged.

    This class adds no logic. It holds a `VectorIndex` and forwards to it, so
    the default backend is literally the code that produced every measurement
    in `evaluation/results/`. If this class had reimplemented the search, the
    parity test below would be comparing Qdrant against a reimplementation
    rather than against the system of record.
    """

    name = "faiss"

    def __init__(
        self,
        index: VectorIndex | None = None,
        config: Config = CONFIG,
        provenance: Provenance | None = None,
    ) -> None:
        self.config = config
        self.index = index if index is not None else VectorIndex(config)
        # Loaded lazily and only if a filtered search is actually requested:
        # the unfiltered path is the one every query takes, and it must not
        # pay for reading the manifests.
        self._provenance = provenance
        self._position_cache: dict[str, int] | None = None

    @classmethod
    def load(cls, config: Config = CONFIG) -> FaissFlatStore:
        return cls(VectorIndex.load(config), config)

    @property
    def provenance(self) -> Provenance:
        if self._provenance is None:
            self._provenance = load_provenance(self.config)
        return self._provenance

    @property
    def chunks(self) -> list[Chunk]:
        return self.index.chunks

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self.index.build(chunks, vectors)
        # The position map describes the OLD contents; drop it with them.
        self._position_cache = None

    def search(
        self,
        query_vec: np.ndarray,
        k: int,
        filter: dict[str, Any] | None = None,
    ) -> list[VectorHit]:
        if filter is None:
            return self._search_unfiltered(query_vec, k)

        # FAISS flat has no filtering, so this over-fetches and discards.
        #
        # THE FAILURE MODE, STATED: if the filter is more selective than
        # 1/_FILTER_OVERFETCH of the corpus, this returns fewer than k results
        # even though more exist deeper in the ranking. It logs when that
        # happens rather than pretending the page was full - a silently short
        # page looks like "the corpus has nothing else", which is a different
        # and much more misleading statement.
        wanted = min(k * _FILTER_OVERFETCH, self.count())
        candidates = self._search_unfiltered(query_vec, wanted)
        kept = [
            hit for hit in candidates if _matches(hit.chunk, filter, self.provenance)
        ][:k]
        if len(kept) < k and wanted < self.count():
            logger.warning(
                "faiss_filtered_search_short: wanted %d, got %d from an "
                "over-fetch of %d; the filter is more selective than the "
                "over-fetch factor allows",
                k, len(kept), wanted,
            )
        return kept

    @property
    def _positions(self) -> dict[str, int]:
        """chunk_id -> index position, built once.

        The first version of this built the map INSIDE `_search_unfiltered`,
        which meant 85,153 dict insertions on every single query. It cost
        about 16 ms per search - more than the FAISS scan itself - and it was
        invisible until the benchmark reported FAISS at 13.77 ms p95 while the
        parity run, which goes through this wrapper, reported 30 ms. A wrapper
        that is supposed to add nothing was the dominant cost.

        Keyed on `chunk_id` rather than `id(chunk)`: object identity is not
        stable across anything that rebuilds the list, and a stale identity
        map would silently return position -1.
        """
        if self._position_cache is None:
            self._position_cache = {
                chunk.chunk_id: position
                for position, chunk in enumerate(self.index.chunks)
            }
        return self._position_cache

    def _search_unfiltered(self, query_vec: np.ndarray, k: int) -> list[VectorHit]:
        hits = self.index.search(query_vec, k)
        positions = self._positions
        return [
            VectorHit(
                chunk=chunk, score=score, position=positions.get(chunk.chunk_id, -1)
            )
            for chunk, score in hits
        ]

    def count(self) -> int:
        return len(self.index)

    @property
    def version(self) -> str:
        return _corpus_version(self.index.chunks, self.config)


class QdrantStore(VectorStore):
    """Qdrant over its HTTP API, as a read-side vector store.

    WHY HTTP AND NOT `qdrant-client`. The official client imports `grpc` at
    package import time, and on this machine `grpcio`'s native extension is
    blocked by an Application Control policy
    (`ImportError: DLL load failed while importing cygrpc`). Rather than make
    the whole project depend on a native wheel that may be blocked, this
    talks to Qdrant's documented REST API with `requests`, which the project
    already depends on for the corpus fetchers. The surface used is small -
    create collection, upsert points, search - and stable.

    WHAT IT DOES NOT HOLD. Chunk text, sections and titles are not in Qdrant.
    The payload carries `chunk_id`, `tier`, `cancer_type` and `license` as the
    brief specifies, which is what a payload filter needs and nothing more.
    Result identity comes back as the point id, which is the chunk's position
    in the same metadata list FAISS uses.
    """

    name = "qdrant"

    def __init__(
        self,
        chunks: list[Chunk],
        config: Config = CONFIG,
        url: str | None = None,
        collection: str | None = None,
        timeout: float = 30.0,
        provenance: Provenance | None = None,
        exact: bool = False,
    ) -> None:
        self.config = config
        self.chunks = list(chunks)
        self.provenance = provenance if provenance is not None else {}
        # `exact=True` asks Qdrant to bypass its HNSW graph and scan, which is
        # what FAISS IndexFlatIP does. Off by default, because the whole point
        # of Qdrant here is the approximate graph; available because it is the
        # only way to tell an APPROXIMATION apart from a DISAGREEMENT when the
        # two backends return different top-20 lists.
        self.exact = exact
        self.url = (url or config.qdrant_url).rstrip("/")
        self.collection = collection or config.qdrant_collection
        self.timeout = timeout
        self._session = None
        self._checked_payload = False

    # ------------------------------------------------------------------ setup
    @classmethod
    def load(cls, config: Config = CONFIG) -> QdrantStore:
        """Load the chunk metadata and attach to an existing collection.

        The metadata comes from the same `chunk_metadata.json` the FAISS path
        uses - the files stay the source of truth - so this does not need the
        FAISS binary index to exist, only the metadata beside it.
        """
        metadata_path = Path(config.metadata_path)
        if not metadata_path.exists():
            raise IndexNotBuiltError(
                "Chunk metadata is missing, so the Qdrant backend has nothing "
                f"to resolve point ids against.\n  Missing: {metadata_path}\n"
                "  Fix: run  python scripts/build_index.py"
            )
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        chunks = [Chunk.from_dict(item) for item in payload["chunks"]]

        store = cls(chunks, config)
        remote = store.count()
        if remote != len(chunks):
            raise RuntimeError(
                f"Qdrant collection {store.collection!r} holds {remote} points "
                f"but the chunk metadata has {len(chunks)} chunks. The "
                "collection is stale.\n"
                "  Fix: run  python scripts/qdrant_sync.py"
            )
        logger.info(
            "Attached to Qdrant collection %r: %d points at %s",
            store.collection, remote, store.url,
        )
        return store

    @property
    def session(self):
        if self._session is None:
            import requests

            self._session = requests.Session()
        return self._session

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        import requests

        try:
            response = self.session.request(
                method, f"{self.url}{path}", timeout=self.timeout, **kwargs
            )
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Qdrant is not reachable at {self.url}: {exc}\n"
                "  Fix: docker compose up -d qdrant"
            ) from exc
        if response.status_code >= 400:
            raise RuntimeError(
                f"Qdrant {method} {path} failed with {response.status_code}: "
                f"{response.text[:300]}"
            )
        return response.json()

    def ensure_collection(self, dimension: int, recreate: bool = False) -> None:
        """Create the collection with COSINE distance.

        Cosine, not Dot, and the difference matters for parity rather than for
        ranking. The embeddings are unit-norm, so for them cosine and dot
        produce the same ORDER - but Qdrant's Cosine distance normalises
        stored and query vectors itself, which makes the returned SCORES
        directly comparable with FAISS inner products on unit vectors. Dot
        would also be correct here and would stop being correct the moment a
        non-normalised vector was ever inserted.
        """
        if recreate:
            with contextlib.suppress(RuntimeError):
                # Deleting a collection that does not exist is not an error
                # here - `recreate` means "end up with an empty one".
                #
                # The loop below then waits for the delete to take effect:
                # without it the GET can still find the old collection,
                # ensure_collection returns early, and the upsert lands on top
                # of stale points.
                self._request("DELETE", f"/collections/{self.collection}?timeout=60")
            for _ in range(30):
                try:
                    self._request("GET", f"/collections/{self.collection}")
                except RuntimeError:
                    break
                time.sleep(1.0)
        existing = None
        try:
            existing = self._request("GET", f"/collections/{self.collection}")
        except RuntimeError:
            existing = None
        if existing is not None:
            return
        self._request(
            "PUT",
            f"/collections/{self.collection}",
            json={"vectors": {"size": int(dimension), "distance": "Cosine"}},
        )
        # Payload indexes for the fields the brief names as filterable. Without
        # them Qdrant filters by scanning, which is exactly the cost one
        # switches to Qdrant to avoid.
        for field in ("tier", "cancer_type", "license"):
            try:
                self._request(
                    "PUT",
                    f"/collections/{self.collection}/index",
                    json={"field_name": field, "field_schema": "keyword"},
                )
            except RuntimeError as exc:
                logger.warning("qdrant_payload_index_failed field=%s: %s", field, exc)

    # ------------------------------------------------------------------ write
    def add(
        self,
        chunks: list[Chunk],
        vectors: np.ndarray,
        batch_size: int = 512,
        recreate: bool = False,
        progress: bool = False,
        provenance: Provenance | None = None,
    ) -> None:
        if len(chunks) != vectors.shape[0]:
            raise ValueError(
                f"chunk/vector count mismatch: {len(chunks)} chunks vs "
                f"{vectors.shape[0]} vectors"
            )
        if vectors.dtype != np.float32:
            vectors = vectors.astype(np.float32)

        norms = np.linalg.norm(vectors, axis=1)
        if vectors.shape[0] and not np.allclose(norms, 1.0, atol=1e-3):
            raise ValueError(
                "Embeddings are not L2-normalized. The same guard as the FAISS "
                f"path: norm range [{norms.min():.4f}, {norms.max():.4f}]"
            )

        self.chunks = list(chunks)
        if provenance is not None:
            self.provenance = provenance
        self.ensure_collection(int(vectors.shape[1]), recreate=recreate)

        total = len(chunks)
        started = time.perf_counter()
        for start in range(0, total, batch_size):
            stop = min(start + batch_size, total)
            points = [
                {
                    # The point id IS the position in the metadata list, which
                    # is what makes result identity identical to the FAISS path.
                    "id": position,
                    "vector": vectors[position].tolist(),
                    "payload": _payload_for(chunks[position], self.provenance),
                }
                for position in range(start, stop)
            ]
            self._request(
                "PUT",
                f"/collections/{self.collection}/points?wait=true",
                json={"points": points},
            )
            if progress and (stop % (batch_size * 20) == 0 or stop == total):
                elapsed = time.perf_counter() - started
                rate = stop / elapsed if elapsed else 0.0
                print(
                    f"  upserted {stop:,}/{total:,} ({rate:,.0f}/s)",
                    flush=True,
                )

    # ------------------------------------------------------------------ query
    def search(
        self,
        query_vec: np.ndarray,
        k: int,
        filter: dict[str, Any] | None = None,
    ) -> list[VectorHit]:
        vector = np.asarray(query_vec, dtype=np.float32).reshape(-1)
        body: dict[str, Any] = {
            "vector": vector.tolist(),
            "limit": int(k),
            "with_payload": True,
        }
        if self.exact:
            body["params"] = {"exact": True}
        if filter:
            body["filter"] = {
                "must": [
                    {"key": key, "match": {"value": value}}
                    for key, value in filter.items()
                ]
            }
        payload = self._request(
            "POST", f"/collections/{self.collection}/points/search", json=body
        )

        hits: list[VectorHit] = []
        for item in payload.get("result", []):
            position = int(item["id"])
            if not 0 <= position < len(self.chunks):
                raise RuntimeError(
                    f"Qdrant returned point id {position}, which is outside the "
                    f"{len(self.chunks)} chunks in the metadata. The collection "
                    "was built against a different index."
                )
            chunk = self.chunks[position]
            self._verify_payload_once(item, chunk, position)
            hits.append(
                VectorHit(chunk=chunk, score=float(item["score"]), position=position)
            )
        return hits

    def _verify_payload_once(
        self, item: dict[str, Any], chunk: Chunk, position: int
    ) -> None:
        """Check the payload's chunk_id against the resolved chunk, once.

        Once, not on every hit: this is a wiring check, not a per-result
        guarantee, and running it on every hit of every query would add a
        string comparison to the hot path for no further information. If the
        collection was built against a different index, the very first query
        says so.
        """
        if self._checked_payload:
            return
        self._checked_payload = True
        stored = (item.get("payload") or {}).get("chunk_id")
        if stored and stored != chunk.chunk_id:
            raise RuntimeError(
                "Qdrant collection does not match the chunk metadata: point "
                f"{position} carries chunk_id {stored!r} but position "
                f"{position} in the metadata is {chunk.chunk_id!r}.\n"
                "  Fix: run  python scripts/qdrant_sync.py --recreate"
            )

    def count(self) -> int:
        """Exact point count.

        NOT `collections/<c>.points_count`, which is what this used first and
        which over-reports while Qdrant is still merging segments: immediately
        after upserting 85,153 points it returned 103,234, because segments
        held not-yet-merged versions of the same ids. It settles to the right
        number once optimisation finishes, which makes it exactly the kind of
        value that is correct whenever you check it twice and wrong when a
        script checks it once.

        `/points/count` with `exact: true` is authoritative at any moment.
        """
        payload = self._request(
            "POST",
            f"/collections/{self.collection}/points/count",
            json={"exact": True},
        )
        return int(payload["result"]["count"] or 0)

    def wait_until_ready(self, timeout: float = 600.0) -> str:
        """Block until the collection's status is `green`.

        Searching during optimisation measures a moving target, and the
        benchmark would attribute the variance to the index. Returns the final
        status so a caller can report that it did not settle rather than
        silently proceeding.
        """
        deadline = time.perf_counter() + timeout
        status = "unknown"
        while time.perf_counter() < deadline:
            payload = self._request("GET", f"/collections/{self.collection}")
            status = str(payload["result"]["status"])
            if status == "green":
                return status
            time.sleep(2.0)
        logger.warning("qdrant_collection_not_green status=%s", status)
        return status

    @property
    def version(self) -> str:
        # Deliberately the SAME function the FAISS store uses. Two backends
        # over one corpus describe one corpus; a version that differed by
        # backend would invalidate every cached answer on a backend switch and
        # would make `index_version` mean "which store am I using", which is
        # not what any consumer of it wants to know.
        return _corpus_version(self.chunks, self.config)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
Provenance = dict[str, dict[str, str]]


def load_provenance(config: Config = CONFIG) -> Provenance:
    """document_id -> {cancer_type, license}, read from the fetch manifests.

    WHY THIS IS NOT ON `Chunk`. `cancer_type` and `license` are properties of
    a DOCUMENT and are recorded by the fetchers in `data/manifests/*.json`;
    the chunker never sees them. Adding them to `Chunk` would mean touching
    chunking and rebuilding the index to change a reporting label, so they are
    joined here instead - the same join `service/repositories/corpus.py` does
    for the Corpus page.

    A document with no manifest row gets "unknown" rather than being dropped:
    the 24 pre-scale documents predate the manifests, and a filter should be
    able to exclude them explicitly rather than have them silently absent.
    """
    manifest_dir = config.project_root / "data" / "manifests"
    provenance: Provenance = {}
    if not manifest_dir.exists():
        logger.warning("no_manifest_dir path=%s", manifest_dir)
        return provenance
    for path in sorted(manifest_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("manifest_unreadable file=%s", path.name)
            continue
        for row in payload.get("documents", []):
            document_id = row.get("document_id")
            if not document_id:
                continue
            provenance[document_id] = {
                "cancer_type": row.get("cancer_type") or "unknown",
                "license": row.get("license") or "unknown",
            }
    return provenance


def _payload_for(chunk: Chunk, provenance: Provenance | None = None) -> dict[str, Any]:
    """The payload the brief specifies, and nothing else.

    No text, no title, no section. Qdrant is a read-side vector store; the
    chunk's content lives in the metadata file, which is the source of truth.
    Duplicating it here would create a second copy that can disagree.
    """
    row = (provenance or {}).get(chunk.document_id, {})
    return {
        "chunk_id": chunk.chunk_id,
        "tier": chunk.source_tier,
        "cancer_type": row.get("cancer_type", "unknown"),
        "license": row.get("license", "unknown"),
    }


def _matches(
    chunk: Chunk, filter: dict[str, Any], provenance: Provenance | None = None
) -> bool:
    payload = _payload_for(chunk, provenance)
    return all(payload.get(key) == value for key, value in filter.items())


def _corpus_version(chunks: list[Chunk], config: Config) -> str:
    """The index version, from the one definition of it.

    This used to hash the chunk ids here, which produced a correct-but-
    different string from the one `RAGPipeline.index_version` stamps on every
    response - so the Postgres projection was keyed on a version the
    dashboard never displays. See `src/index_identity.py`.
    """
    from .index_identity import compute_index_version

    return compute_index_version(len(chunks), config)


def open_vector_store(config: Config = CONFIG) -> VectorStore:
    """The selection point. `VECTOR_BACKEND=faiss` (default) or `qdrant`.

    This is the ONLY place that reads the setting. A second read somewhere
    else would be a second chance to disagree about which backend is active,
    and the thing most worth being sure of here is which store answered.
    """
    backend = (config.vector_backend or "faiss").strip().lower()
    if backend == "faiss":
        return FaissFlatStore.load(config)
    if backend == "qdrant":
        return QdrantStore.load(config)
    raise ValueError(
        f"VECTOR_BACKEND={backend!r} is not a known backend. "
        "Use 'faiss' (default) or 'qdrant'."
    )
