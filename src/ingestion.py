"""
Document ingestion.

Walks data/documents/<tier>/*.md, reads each file, and returns Document objects
carrying the metadata the rest of the pipeline needs.

Deduplication is by SHA-256 of the file *text*, never by filename. That gives two
useful properties at once:

  1. Renaming a file does not cause the same content to be indexed twice.
  2. Editing a file changes its hash, so the pipeline can tell that it must be
     re-indexed while genuinely unchanged files are left alone.

The hashes are persisted to an ingestion manifest so build_index.py can report
new / changed / unchanged documents between runs.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable

from .config import CONFIG, Config
from .logging_config import get_logger

logger = get_logger(__name__)


class IngestionError(RuntimeError):
    """Raised only when ingestion cannot proceed at all (no readable documents)."""


@dataclass
class Document:
    """One source markdown file plus its provenance metadata."""

    document_id: str      # stable id: "<tier>/<filename stem>"
    title: str            # human-readable title, from the first H1 or the filename
    source_tier: str      # "patient_facing" | "clinical_reference"
    path: str             # path relative to the project root, for display
    content_hash: str     # SHA-256 of the raw text
    text: str
    # Optional provenance. Hand-written documents have no upstream URL; the
    # Wikipedia tier carries one so a citation can point at the real article.
    # Defaulted, so existing tiers and older indexes are unaffected.
    source_url: str = ""

    @property
    def word_count(self) -> int:
        return len(self.text.split())


def compute_content_hash(text: str) -> str:
    """SHA-256 over the normalized file text.

    Line endings are normalized first so that the same document checked out on
    Windows (CRLF) and Linux (LF) produces the same hash and does not look like
    a spurious edit.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _extract_source_url(text: str) -> str:
    """Read the optional '> Source: <url>' provenance line from the header."""
    match = re.search(r"^>\s*Source:\s*(\S+)\s*$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _extract_title(text: str, fallback: str) -> str:
    """Use the first markdown H1 as the document title if there is one."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    # Fall back to a prettified filename: "type_2_diabetes" -> "Type 2 Diabetes"
    return re.sub(r"[_-]+", " ", fallback).strip().title()


def tier_directories(config: Config = CONFIG) -> list[Path]:
    """Every tier folder to ingest: the default corpus, minus the archive, plus
    any extra roots named in EXTRA_DOCUMENT_DIRS.

    The archive is excluded BY NAME. Relying on the non-recursive `*.md` glob to
    skip it would work today only because archived files sit one level deeper,
    and would silently start ingesting them the day someone drops a file
    directly into archived/.
    """
    dirs = [
        p for p in sorted(Path(config.documents_dir).iterdir())
        if p.is_dir() and p.name != config.archive_dir_name
    ]
    for root in config.extra_document_dirs:
        root = Path(root)
        if not root.is_dir():
            logger.warning("EXTRA_DOCUMENT_DIRS entry %s does not exist; skipped.", root)
            continue
        dirs.extend(p for p in sorted(root.iterdir()) if p.is_dir())
    return dirs


def load_documents(config: Config = CONFIG) -> list[Document]:
    """Load every markdown document under data/documents/<tier>/.

    Sub-directory name == source_tier. Adding a new tier is just adding a folder.
    Files whose content hash has already been seen in this run are skipped as
    exact duplicates.
    """
    documents_dir = Path(config.documents_dir)
    if not documents_dir.exists():
        raise FileNotFoundError(
            f"Documents directory not found: {documents_dir}. "
            "Create data/documents/<tier>/ and add markdown files."
        )

    documents: list[Document] = []
    seen_hashes: dict[str, str] = {}   # content_hash -> document_id that claimed it
    skipped: list[str] = []

    for tier_dir in tier_directories(config):
        tier = tier_dir.name
        for md_path in sorted(tier_dir.glob("*.md")):
            document_id = f"{tier}/{md_path.stem}"

            # One unreadable file must not take down the whole ingestion run.
            # Log it, skip it, keep going - a partial index the operator knows
            # about beats no index at all.
            try:
                raw = md_path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                logger.warning(
                    "Skipping %s: not valid UTF-8 (%s). Re-save the file as UTF-8.",
                    document_id, exc,
                )
                skipped.append(document_id)
                continue
            except (OSError, PermissionError) as exc:
                logger.warning("Skipping %s: could not read file (%s).", document_id, exc)
                skipped.append(document_id)
                continue

            if not raw.strip():
                logger.warning("Skipping %s: file is empty.", document_id)
                skipped.append(document_id)
                continue

            content_hash = compute_content_hash(raw)

            if content_hash in seen_hashes:
                # Dedupe is on content, so this catches a copied file under a
                # new name - which a filename-based check would happily index twice.
                logger.info(
                    "Skipping %s: byte-identical content to %s (SHA-256 %s).",
                    document_id, seen_hashes[content_hash], content_hash[:10],
                )
                skipped.append(document_id)
                continue
            seen_hashes[content_hash] = document_id

            documents.append(
                Document(
                    document_id=document_id,
                    title=_extract_title(raw, md_path.stem),
                    source_tier=tier,
                    path=str(md_path.relative_to(config.project_root)).replace("\\", "/"),
                    content_hash=content_hash,
                    text=raw,
                    source_url=_extract_source_url(raw),
                )
            )

    logger.info(
        "Ingested %d document(s) from %s; skipped %d.",
        len(documents), documents_dir, len(skipped),
    )
    if not documents:
        raise IngestionError(
            f"No readable markdown documents found under {documents_dir}. "
            f"{len(skipped)} file(s) were skipped - check the log for why."
        )

    return documents


# --------------------------------------------------------------------------
# Manifest: lets build_index.py report what actually changed since last build
# --------------------------------------------------------------------------
def load_manifest(config: Config = CONFIG) -> dict[str, str]:
    """Return {document_id: content_hash} from the previous build, or {}."""
    path = Path(config.manifest_path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("documents", {})
    except (json.JSONDecodeError, OSError):
        return {}


def save_manifest(documents: Iterable[Document], config: Config = CONFIG) -> None:
    config.ensure_dirs()
    payload = {
        "documents": {doc.document_id: doc.content_hash for doc in documents},
        "details": [
            {k: v for k, v in asdict(doc).items() if k != "text"} for doc in documents
        ],
    }
    Path(config.manifest_path).write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


def diff_against_manifest(
    documents: list[Document], previous: dict[str, str]
) -> dict[str, list[str]]:
    """Classify documents as new / changed / unchanged / removed vs the manifest."""
    current = {doc.document_id: doc.content_hash for doc in documents}
    return {
        "new": sorted(d for d in current if d not in previous),
        "changed": sorted(
            d for d in current if d in previous and previous[d] != current[d]
        ),
        "unchanged": sorted(
            d for d in current if d in previous and previous[d] == current[d]
        ),
        "removed": sorted(d for d in previous if d not in current),
    }
