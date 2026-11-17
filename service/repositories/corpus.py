"""
Read-only access to the corpus: documents, chunks, statistics, manifests.

WHY THIS READS THE INDEX METADATA RATHER THAN THE MARKDOWN FILES
----------------------------------------------------------------
`chunk_metadata.json` already holds every chunk with its document id, title,
section, tier, role, token count and source URL - and it is the SAME data the
retriever ranks over. Reading the markdown files instead would mean the corpus
browser could show a document the index does not contain, or a section the
chunker split differently, and the Trace page would disagree with the Corpus
page about what a chunk says. One source of truth, and it is the one retrieval
uses.

THE MEMORY PROBLEM, AND HOW IT IS HANDLED
-----------------------------------------
That file is 221 MB of JSON and parses to roughly 1 GB of Python objects. The
API process already holds the same chunks inside the loaded `VectorIndex`, so
parsing the file again would double the largest allocation in the service for
no new information.

So this repository reads chunks **from the loaded index**, not from disk. The
index is already in memory, already aligned with the FAISS vectors, and
already the thing retrieval uses. Documents are derived from it by grouping,
and the per-document provenance (licence, source, cancer type, fetch date)
comes from the small manifest files in `data/manifests/`.

Invariant 5 is satisfied structurally: every method here either returns one
object or takes a page slice. Nothing in this file can return the whole
corpus.
"""

from __future__ import annotations

import contextlib
import json
import re
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ..core.logging import get_logger
from src.corpus_sources import cancer_keys_in

logger = get_logger(__name__)


@dataclass
class ManifestRow:
    """Provenance for one document, from a fetch manifest."""

    document_id: str
    source: str | None = None
    url: str | None = None
    license: str | None = None
    cancer_type: str | None = None
    words: int | None = None
    fetched_at: datetime | None = None
    source_type: str | None = None


@dataclass
class DocumentRecord:
    """One document, assembled from the index plus its manifest row."""

    document_id: str
    title: str
    source_tier: str
    chunk_count: int
    token_total: int
    sections: list[str] = field(default_factory=list)
    source_url: str | None = None
    cancer_type: str | None = None
    source: str | None = None
    source_type: str | None = None
    license: str | None = None
    words: int | None = None
    fetched_at: datetime | None = None
    content_hash: str | None = None
    path: str | None = None


def _parse_datetime(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class CorpusRepository:
    """Indexes the loaded chunk list once, then serves pages from it.

    Built in the lifespan handler after the pipeline loads, and rebuilt on an
    index swap. The derived structures are small - counts and id lists, not
    copies of the text - so this costs a few MB on top of the index that is
    already resident.
    """

    def __init__(self, chunks: Iterable[Any], manifest_dir: Path, index_dir: Path) -> None:
        self._chunks: dict[str, Any] = {}
        self._by_document: dict[str, list[str]] = {}
        self._documents: dict[str, DocumentRecord] = {}
        self._manifest_rows: dict[str, ManifestRow] = {}
        self._ingestion_details: dict[str, dict[str, Any]] = {}
        self.index_dir = index_dir
        self.manifest_dir = manifest_dir

        self._load_manifests(manifest_dir)
        self._load_ingestion_manifest(index_dir)
        self._index_chunks(chunks)

    # ------------------------------------------------------------ building
    def _load_manifests(self, manifest_dir: Path) -> None:
        if not manifest_dir.exists():
            logger.warning("no_manifest_dir", extra={"path": str(manifest_dir)})
            return
        for path in sorted(manifest_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                logger.warning("manifest_unreadable", extra={"file": path.name})
                continue
            for row in payload.get("documents", []):
                document_id = row.get("document_id")
                if not document_id:
                    continue
                self._manifest_rows[document_id] = ManifestRow(
                    document_id=document_id,
                    source=row.get("source"),
                    url=row.get("url"),
                    license=row.get("license"),
                    cancer_type=row.get("cancer_type"),
                    words=row.get("words"),
                    fetched_at=_parse_datetime(row.get("fetched_at")),
                    source_type=row.get("source_type"),
                )

    def _load_ingestion_manifest(self, index_dir: Path) -> None:
        path = index_dir / "ingestion_manifest.json"
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for detail in payload.get("details", []):
            document_id = detail.get("document_id")
            if document_id:
                self._ingestion_details[document_id] = detail

    def _index_chunks(self, chunks: Iterable[Any]) -> None:
        for chunk in chunks:
            self._chunks[chunk.chunk_id] = chunk
            self._by_document.setdefault(chunk.document_id, []).append(chunk.chunk_id)

        for document_id, chunk_ids in self._by_document.items():
            members = [self._chunks[cid] for cid in chunk_ids]
            first = members[0]
            sections: list[str] = []
            for chunk in members:
                if chunk.section not in sections:
                    sections.append(chunk.section)
            manifest = self._manifest_rows.get(document_id)
            ingestion = self._ingestion_details.get(document_id, {})
            self._documents[document_id] = DocumentRecord(
                document_id=document_id,
                title=first.title,
                source_tier=first.source_tier,
                chunk_count=len(members),
                token_total=sum(int(c.token_count or 0) for c in members),
                sections=sections,
                source_url=(getattr(first, "source_url", "") or None)
                or (manifest.url if manifest else None),
                cancer_type=manifest.cancer_type if manifest else None,
                source=manifest.source if manifest else None,
                source_type=manifest.source_type if manifest else None,
                license=manifest.license if manifest else None,
                words=(manifest.words if manifest else None) or ingestion.get("word_count"),
                fetched_at=manifest.fetched_at if manifest else None,
                content_hash=ingestion.get("content_hash"),
                path=ingestion.get("path"),
            )

    # ------------------------------------------------------------- queries
    @property
    def document_count(self) -> int:
        return len(self._documents)

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def list_documents(
        self,
        *,
        tier: str | None = None,
        cancer_type: str | None = None,
        source: str | None = None,
        license_filter: str | None = None,
        search: str | None = None,
        sort: str = "title",
        order: str = "asc",
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[DocumentRecord], int]:
        """A page of documents, filtered and sorted server-side.

        Returns (page_items, total_matching). The total is the count AFTER
        filtering, because that is what pagination has to be computed from -
        reporting the unfiltered total would make the last page unreachable.
        """
        rows = list(self._documents.values())

        if tier:
            rows = [r for r in rows if r.source_tier == tier]
        if cancer_type:
            rows = [r for r in rows if r.cancer_type == cancer_type]
        if source:
            rows = [r for r in rows if r.source == source]
        if license_filter:
            needle = license_filter.lower()
            rows = [r for r in rows if needle in (r.license or "").lower()]
        if search:
            needle = search.lower()
            rows = [r for r in rows if needle in r.title.lower()]

        keys = {
            "title": lambda r: r.title.lower(),
            "chunks": lambda r: r.chunk_count,
            "words": lambda r: r.words or r.token_total,
            "tier": lambda r: (r.source_tier, r.title.lower()),
        }
        rows.sort(key=keys.get(sort, keys["title"]), reverse=order == "desc")

        total = len(rows)
        start = (page - 1) * page_size
        return rows[start : start + page_size], total

    def get_document(self, document_id: str) -> DocumentRecord | None:
        return self._documents.get(document_id)

    def document_chunks(
        self, document_id: str, *, page: int = 1, page_size: int = 25
    ) -> tuple[list[Any], int]:
        """A page of one document's chunks, in document order.

        Paginated because a single FDA label runs to 60+ chunks and a PDQ
        health-professional summary can exceed 100 - returning them all would
        breach invariant 5 on a single document.
        """
        chunk_ids = self._by_document.get(document_id, [])
        total = len(chunk_ids)
        start = (page - 1) * page_size
        slice_ids = chunk_ids[start : start + page_size]
        return [self._chunks[cid] for cid in slice_ids], total

    def get_chunk(self, chunk_id: str) -> Any | None:
        return self._chunks.get(chunk_id)

    # ----------------------------------------------- expansion lookups (read-only)
    def section_chunks(self, document_id: str, section: str) -> list[Any]:
        """Every chunk of one document under the same heading path, in document order."""
        return [
            self._chunks[cid]
            for cid in self._by_document.get(document_id, [])
            if self._chunks[cid].section == section
        ]

    def document_cancers(self, document_id: str) -> set[str]:
        """Cancer types a document NAMES in its title, section headings and indication or
        condition text. A metadata lookup (cached); retrieval is not involved."""
        cache = self.__dict__.setdefault("_doc_cancers", {})
        if document_id in cache:
            return cache[document_id]
        ids = self._by_document.get(document_id, [])
        chunks = [self._chunks[c] for c in ids]
        pieces = [chunks[0].title] if chunks else []
        pieces += sorted({c.section for c in chunks if c.section})
        pieces += [c.text for c in chunks if re.search(r"indication|condition", c.section or "", re.IGNORECASE)][:6]
        cache[document_id] = cancer_keys_in(*pieces)
        return cache[document_id]

    def active_moieties(self) -> dict[str, set[str]]:
        """document_id -> active moieties, read from the `> Active moiety:` line of the
        STORED document file (the provenance stanza is no longer part of any chunk's text).
        A metadata lookup; no retrieval is involved."""
        cached = getattr(self, "_moieties", None)
        if cached is not None:
            return cached
        from src.config import CONFIG

        found: dict[str, set[str]] = {}
        for document_id, ids in self._by_document.items():
            if not ids or not document_id.startswith("clinical_reference/"):
                continue
            path = Path(CONFIG.documents_dir) / f"{document_id}.md"
            try:
                with path.open(encoding="utf-8") as handle:
                    head = handle.read(3000)
            except OSError:
                head = self._chunks[ids[0]].text         # a corpus without the file: fall back to the chunk
            match = re.search(r"^>\s*Active moiety:\s*(.+)$", head, re.MULTILINE | re.IGNORECASE)
            if match:
                found[document_id] = {
                    part.strip().lower() for part in re.split(r"[;,]", match.group(1)) if part.strip()
                }
        self._moieties = found
        return found

    def documents_for_drug(self, drug: str) -> list[dict[str, str]]:
        """Every document whose active moiety or title contains `drug`, labelled by its
        source type. Order: FDA labels first, then everything else, each by title."""
        from src.source_labels import source_label

        needle = drug.strip().lower()
        if not needle:
            return []
        moieties = self.active_moieties()
        rows = []
        for document_id, record in self._documents.items():
            in_moiety = any(needle in m for m in moieties.get(document_id, ()))
            if in_moiety or needle in record.title.lower():
                rows.append({
                    "document_id": document_id,
                    "title": record.title,
                    "source_label": source_label(record.source_type, document_id, record.source_tier),
                    "_rank": "0" if in_moiety else "1",
                })
        rows.sort(key=lambda r: (r["_rank"], r["title"].lower()))
        for row in rows:
            row.pop("_rank")
        return rows

    def chunk_position(self, chunk_id: str) -> int | None:
        chunk = self._chunks.get(chunk_id)
        if chunk is None:
            return None
        ids = self._by_document.get(chunk.document_id, [])
        try:
            return ids.index(chunk_id) + 1
        except ValueError:
            return None

    # ---------------------------------------------------------- statistics
    def facets(self) -> dict[str, list[str]]:
        """Distinct filter values, for the UI's dropdowns.

        Returned as a small list of strings rather than making the client
        derive them from a full corpus download - which is the obvious way to
        breach invariant 5 by accident.
        """
        tiers: set[str] = set()
        cancer_types: set[str] = set()
        sources: set[str] = set()
        licenses: set[str] = set()
        for row in self._documents.values():
            tiers.add(row.source_tier)
            if row.cancer_type:
                cancer_types.add(row.cancer_type)
            if row.source:
                sources.add(row.source)
            if row.license:
                licenses.add(row.license)
        return {
            "tiers": sorted(tiers),
            "cancer_types": sorted(cancer_types),
            "sources": sorted(sources),
            "licenses": sorted(licenses),
        }

    def statistics(self) -> dict[str, Any]:
        """Everything GET /corpus/stats needs, computed from the loaded index."""
        from src.config import TIER_LABELS
        from src.corpus_sources import GENERAL_KEY, cancer_label

        total_documents = len(self._documents) or 1

        tier_documents: dict[str, int] = {}
        tier_chunks: dict[str, int] = {}
        tier_words: dict[str, int] = {}
        cancer_documents: dict[str, int] = {}
        cancer_chunks: dict[str, int] = {}
        licenses: dict[str, int] = {}
        sources: dict[str, int] = {}

        for row in self._documents.values():
            tier_documents[row.source_tier] = tier_documents.get(row.source_tier, 0) + 1
            tier_chunks[row.source_tier] = tier_chunks.get(row.source_tier, 0) + row.chunk_count
            tier_words[row.source_tier] = tier_words.get(row.source_tier, 0) + (
                row.words or row.token_total
            )
            key = row.cancer_type or GENERAL_KEY
            cancer_documents[key] = cancer_documents.get(key, 0) + 1
            cancer_chunks[key] = cancer_chunks.get(key, 0) + row.chunk_count
            licenses[row.license or "(none recorded)"] = (
                licenses.get(row.license or "(none recorded)", 0) + 1
            )
            sources[row.source or "(pre-scale, no manifest)"] = (
                sources.get(row.source or "(pre-scale, no manifest)", 0) + 1
            )

        tiers = [
            {
                "tier": tier,
                "label": TIER_LABELS.get(tier, tier),
                "documents": count,
                "chunks": tier_chunks.get(tier, 0),
                "words": tier_words.get(tier, 0),
                "chunks_per_document": round(tier_chunks.get(tier, 0) / count, 2),
                "share_of_documents_percent": round(100 * count / total_documents, 2),
            }
            for tier, count in sorted(tier_documents.items(), key=lambda kv: -kv[1])
        ]

        cancer_types = [
            {
                "key": key,
                "label": cancer_label(key),
                "documents": count,
                "chunks": cancer_chunks.get(key, 0),
                "share_of_documents_percent": round(100 * count / total_documents, 2),
            }
            for key, count in sorted(cancer_documents.items(), key=lambda kv: -kv[1])
        ]

        tokens = [int(c.token_count or 0) for c in self._chunks.values()]
        chunk_sizes = None
        if tokens:
            from src.config import CONFIG

            ordered = sorted(tokens)
            below = sum(1 for t in tokens if t < CONFIG.min_chunk_tokens)
            chunk_sizes = {
                "total_chunks": len(tokens),
                "min_tokens": ordered[0],
                "median_tokens": float(statistics.median(ordered)),
                "p95_tokens": float(ordered[min(int(0.95 * len(ordered)), len(ordered) - 1)]),
                "max_tokens": ordered[-1],
                "target_tokens": CONFIG.chunk_size_tokens,
                "min_chunk_tokens_config": CONFIG.min_chunk_tokens,
                "below_min_tokens": below,
                "below_min_tokens_percent": round(100 * below / len(tokens), 2),
            }

        return {
            "documents": len(self._documents),
            "chunks": len(self._chunks),
            "words": sum(tier_words.values()),
            "tiers": tiers,
            "cancer_types": cancer_types,
            "licenses": dict(sorted(licenses.items(), key=lambda kv: -kv[1])),
            "sources": dict(sorted(sources.items(), key=lambda kv: -kv[1])),
            "chunk_sizes": chunk_sizes,
            "largest_tier_share_percent": max(
                (t["share_of_documents_percent"] for t in tiers), default=0.0
            ),
            "largest_cancer_type_share_percent": max(
                (c["share_of_documents_percent"] for c in cancer_types), default=0.0
            ),
            "named_cancer_types": sum(1 for key in cancer_documents if key != GENERAL_KEY),
        }

    def index_info(self) -> dict[str, Any]:
        """File sizes and build metadata for the loaded index."""
        from src.config import CONFIG

        def size_mb(path: Path) -> float | None:
            try:
                return round(path.stat().st_size / (1024 * 1024), 2)
            except OSError:
                return None

        built_at = None
        metadata_path = Path(CONFIG.metadata_path)
        with contextlib.suppress(OSError):
            # Missing or unreadable index metadata just means the build time
            # is unknown; the endpoint reports it as absent.
            built_at = datetime.fromtimestamp(metadata_path.stat().st_mtime)

        dimension = None
        embedding_model = CONFIG.embedding_model
        try:
            # Only the small header of the metadata file is needed, and reading
            # the whole 221 MB document to get two fields would be absurd. The
            # keys sit before the "chunks" array, so a bounded prefix read is
            # enough - and it degrades gracefully if the layout changes.
            with metadata_path.open(encoding="utf-8") as handle:
                prefix = handle.read(400)
            for field_name in ("dimension", "embedding_model"):
                marker = f'"{field_name}"'
                if marker in prefix:
                    tail = prefix.split(marker, 1)[1].lstrip(": ")
                    if field_name == "dimension":
                        digits = "".join(ch for ch in tail[:12] if ch.isdigit())
                        dimension = int(digits) if digits else None
                    else:
                        embedding_model = tail.split('"')[1] if '"' in tail else embedding_model
        except OSError:
            pass

        return {
            "built_at": built_at,
            "embedding_model": embedding_model,
            "cross_encoder_model": CONFIG.cross_encoder_model,
            "dimension": dimension,
            "faiss_size_mb": size_mb(Path(CONFIG.faiss_index_path)),
            "bm25_size_mb": size_mb(Path(CONFIG.bm25_path)),
            "metadata_size_mb": size_mb(metadata_path),
        }
