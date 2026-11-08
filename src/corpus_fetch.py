"""
Shared machinery for the five corpus fetchers.

The small corpus was fetched by two scripts that could each hold the whole job
in memory, finish in under a minute, and be re-run from scratch when something
went wrong. At 4,000+ documents none of that is true any more, so the things
that were previously fine to improvise become requirements:

RESUMABLE. Every raw download is cached on disk under data/cache/<source>/
before it is parsed, keyed by a stable id. A re-run re-reads the cache and
re-fetches only what is missing, so an interrupted fetch costs the records it
had not reached, not the whole run. The cache is gitignored: it is the upstream
bytes, not our work, and it is large.

POLITE. One shared delay between requests per source, plus retry-with-backoff
on 429 and 5xx that honours Retry-After when the server sends it. The sources
here are public services run by the NIH, EMBL-EBI and NLM; hammering them is
both rude and the fastest way to get blocked mid-run.

SKIPS, NEVER CRASHES. A malformed record is logged with its id and the reason
and the run continues. At this scale "one bad record stops the build" would
mean a build that essentially never completes. Every skip is counted and lands
in the fetch manifest, so a quiet 30% loss cannot hide.

QUALITY-FILTERED, WITH THE FILTER REPORTED. Minimum word count, English only,
oncology only, content-hash dedup, and retraction dropping. Each rejection is
recorded under its reason, because "we fetched 4,000 documents" and "4,000
documents passed a filter nobody can see" are different claims.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import requests

from .config import CONFIG
from .corpus_sources import classify_cancer_type, is_oncology_text
from .ingestion import compute_content_hash
from .logging_config import get_logger

logger = get_logger(__name__)

CACHE_ROOT = CONFIG.project_root / "data" / "cache"
MANIFEST_DIR = CONFIG.project_root / "data" / "manifests"

# Identifies this client to every upstream service. A real contact string
# matters on these APIs; a student project name plus purpose is the honest
# version of that and is what their usage policies ask for.
USER_AGENT = (
    "DomainRAG-demo/2.0 (educational student project; oncology RAG evaluation; "
    "contact: via project repository)"
)

# Licences that permit redistribution of the cleaned text. Europe PMC reports
# these lowercase in its `license` field. Anything not on this list is SKIPPED
# rather than included with a caveat - a licence we cannot name is a licence we
# cannot comply with.
REUSE_PERMITTING_LICENSES: tuple[str, ...] = (
    "cc by", "cc-by", "cc by 4.0", "cc by 3.0",
    "cc0", "cc-0", "public domain", "pd",
)


# --------------------------------------------------------------------------
# HTTP with an on-disk cache
# --------------------------------------------------------------------------
class FetchError(RuntimeError):
    """A download failed in a way the caller should record and skip."""


@dataclass
class CachedSession:
    """A polite, resumable HTTP client with a gzipped on-disk cache.

    `source` names the cache sub-directory. `delay` is the minimum gap between
    two requests that actually hit the network - a cache hit costs nothing and
    is not delayed, which is what makes a resumed run fast.
    """

    source: str
    delay: float = 0.34
    timeout: int = 90
    max_retries: int = 4
    refresh: bool = False
    session: requests.Session = field(default_factory=requests.Session)
    _last_request: float = 0.0
    hits: int = 0
    misses: int = 0
    errors: int = 0

    def __post_init__(self) -> None:
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.cache_dir = CACHE_ROOT / self.source
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ---- cache paths -----------------------------------------------------
    def _cache_path(self, key: str) -> Path:
        """Cache file for a key.

        Keys are sharded two levels deep by a hash prefix. 1,500 files in one
        directory is slow to list on Windows and slower still on OneDrive;
        256 directories of a few dozen files each is not.
        """
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)[:120]
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        shard = self.cache_dir / digest[:2]
        shard.mkdir(parents=True, exist_ok=True)
        return shard / f"{safe}.{digest[:8]}.gz"

    def cached(self, key: str) -> bytes | None:
        path = self._cache_path(key)
        if not path.exists() or self.refresh:
            return None
        try:
            return gzip.decompress(path.read_bytes())
        except (OSError, gzip.BadGzipFile) as exc:
            logger.warning("Cache entry %s unreadable (%s); will re-fetch.", key, exc)
            return None

    def store(self, key: str, payload: bytes) -> None:
        self._cache_path(key).write_bytes(gzip.compress(payload, compresslevel=6))

    # ---- the one network entry point -------------------------------------
    def get(self, url: str, key: str, params: dict[str, Any] | None = None) -> bytes:
        """Return the body for `key`, from cache when possible.

        Raises FetchError after the retries are exhausted. The caller is
        expected to log-and-skip, never to abort the run.
        """
        hit = self.cached(key)
        if hit is not None:
            self.hits += 1
            return hit

        last_error = "no attempt made"
        for attempt in range(1, self.max_retries + 1):
            gap = time.monotonic() - self._last_request
            if gap < self.delay:
                time.sleep(self.delay - gap)
            self._last_request = time.monotonic()
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                backoff = min(2.0 * attempt, 20.0)
                logger.warning("%s attempt %d failed (%s); retrying in %.0fs.",
                               key, attempt, last_error, backoff)
                time.sleep(backoff)
                continue

            if response.status_code == 200:
                self.misses += 1
                self.store(key, response.content)
                return response.content

            if response.status_code in (429, 500, 502, 503, 504):
                retry_after = response.headers.get("Retry-After")
                try:
                    backoff = float(retry_after) if retry_after else min(3.0 * attempt, 30.0)
                except ValueError:
                    backoff = min(3.0 * attempt, 30.0)
                last_error = f"HTTP {response.status_code}"
                logger.warning("%s attempt %d got %s; waiting %.0fs.",
                               key, attempt, last_error, backoff)
                time.sleep(backoff)
                continue

            # 404 and friends are final: retrying cannot help.
            self.errors += 1
            raise FetchError(f"HTTP {response.status_code} for {url}")

        self.errors += 1
        raise FetchError(f"gave up after {self.max_retries} attempts ({last_error})")

    def get_json(self, url: str, key: str, params: dict[str, Any] | None = None) -> Any:
        raw = self.get(url, key, params)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise FetchError(f"invalid JSON for {key}: {exc}") from exc

    def stats(self) -> dict[str, int]:
        return {"cache_hits": self.hits, "downloads": self.misses, "errors": self.errors}


# --------------------------------------------------------------------------
# Quality filters
# --------------------------------------------------------------------------
# Common English function words. A document with none of these in its first few
# hundred words is not English prose - which is the only question being asked
# here. This is deliberately a heuristic and not a language-detection
# dependency: the sources are all English-language services, so this exists to
# catch the occasional non-English abstract and the occasional page of tables,
# not to do general language identification.
_ENGLISH_MARKERS: frozenset[str] = frozenset(
    "the of and to in is was were with for that this these those from are "
    "have has had been not but which patients study results".split()
)

_RETRACTION_RE = re.compile(
    r"\b(retracted|retraction|withdrawn\s+article|expression\s+of\s+concern)\b",
    re.IGNORECASE,
)


@dataclass
class QualityReport:
    """Why documents were rejected, counted by reason."""

    kept: int = 0
    rejected: dict[str, int] = field(default_factory=dict)
    rejected_examples: dict[str, list[str]] = field(default_factory=dict)

    def reject(self, reason: str, document_id: str) -> None:
        self.rejected[reason] = self.rejected.get(reason, 0) + 1
        examples = self.rejected_examples.setdefault(reason, [])
        if len(examples) < 5:
            examples.append(document_id)

    def keep(self) -> None:
        self.kept += 1

    @property
    def total_rejected(self) -> int:
        return sum(self.rejected.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "kept": self.kept,
            "rejected_total": self.total_rejected,
            "rejected_by_reason": dict(sorted(self.rejected.items())),
            "rejected_examples": self.rejected_examples,
        }


def looks_english(text: str, sample_words: int = 400) -> bool:
    """Heuristic English check: function-word density over a leading sample."""
    words = re.findall(r"[a-z']+", text.lower())[:sample_words]
    if len(words) < 20:
        return False
    markers = sum(1 for w in words if w in _ENGLISH_MARKERS)
    return markers / len(words) >= 0.08


def is_retracted(*texts: str) -> bool:
    """True when a source's own text flags the article as retracted."""
    return any(_RETRACTION_RE.search(t) for t in texts if t)


def license_is_reuse_permitting(license_string: str) -> bool:
    """True for CC BY / CC0 / public domain, false for everything else.

    Matching is on a normalized prefix because the field carries values like
    "cc by", "cc by-nc" and "cc by 4.0" in the same column.

    Three modifiers are excluded even though they begin with "cc by":
      nc  - non-commercial; forbids some of the reuse this corpus does.
      nd  - no derivatives; cleaning and excerpting IS a derivative.
      sa  - share-alike. Redistributable, but the brief named CC BY, CC0 and
            public domain specifically, so SA is treated as out of scope here
            rather than quietly broadening the rule. (The pre-existing
            wikipedia_general tier is CC BY-SA and is governed by its own
            fetcher, which labels it as such in every document header.)
    """
    normalized = re.sub(r"\s+", " ", (license_string or "").strip().lower())
    if not normalized:
        return False
    parts = re.split(r"[\s\-]+", normalized)
    if any(modifier in parts for modifier in ("nc", "nd", "sa")):
        return False
    return any(
        normalized == lic or normalized.startswith(lic + " ") or normalized.startswith(lic + "-")
        for lic in REUSE_PERMITTING_LICENSES
    )


@dataclass
class CorpusWriter:
    """Writes documents into a tier, applying the quality filters, and keeps a
    manifest of what was written and what was skipped.

    Dedup is by SHA-256 of the written markdown BODY, reusing
    ingestion.compute_content_hash so the same notion of "same document" is
    used here and at index time. The hash set spans the whole run, so a trial
    record returned by two different condition queries is written once.
    """

    source: str                  # "europepmc", "clinicaltrials", ...
    tier: str                    # target folder under data/documents/
    min_words: int = 120
    require_english: bool = True
    require_oncology: bool = True
    dry_run: bool = False
    report: QualityReport = field(default_factory=QualityReport)
    rows: list[dict[str, Any]] = field(default_factory=list)
    _hashes: dict[str, str] = field(default_factory=dict)
    # Documents this run found already on disk, unchanged. Counted separately
    # from newly written ones so a resumed run's output is honest about which
    # it did.
    unchanged: int = 0

    def __post_init__(self) -> None:
        self.target_dir = CONFIG.documents_dir / self.tier
        if not self.dry_run:
            self.target_dir.mkdir(parents=True, exist_ok=True)

    def seed_hashes_from_disk(self) -> None:
        """Load hashes of documents already on disk in this tier.

        Without this, re-running a fetcher after a partial run would re-write
        every document (harmless) but would also fail to notice that a NEW
        record duplicates an OLD one (not harmless).
        """
        for path in sorted(self.target_dir.glob("*.md")):
            try:
                self._hashes[compute_content_hash(path.read_text(encoding="utf-8"))] = path.stem
            except (OSError, UnicodeDecodeError):
                continue

    def write(
        self,
        stem: str,
        markdown: str,
        *,
        url: str,
        license_string: str,
        cancer_type: str | None = None,
        extra: dict[str, Any] | None = None,
        body_for_checks: str | None = None,
    ) -> bool:
        """Filter, then write one document. Returns True when it was kept."""
        document_id = f"{self.tier}/{stem}"
        body = body_for_checks if body_for_checks is not None else markdown
        words = len(body.split())

        if words < self.min_words:
            self.report.reject(f"too_short (<{self.min_words} words)", document_id)
            return False
        if self.require_english and not looks_english(body):
            self.report.reject("not_english", document_id)
            return False
        if self.require_oncology and not is_oncology_text(body[:4000]):
            self.report.reject("not_oncology", document_id)
            return False

        content_hash = compute_content_hash(markdown)
        already = self._hashes.get(content_hash)
        is_unchanged = already == stem
        if already is not None and not is_unchanged:
            self.report.reject("duplicate_content", document_id)
            return False
        self._hashes[content_hash] = stem

        # A document already on disk under THIS stem with THIS content is the
        # resume case, not a duplicate: the previous run wrote it. It is
        # re-recorded in the manifest and not rewritten, so re-running a
        # fetcher produces a manifest describing the whole tier rather than
        # only the delta - which is what makes the manifest usable as the
        # record of provenance it is supposed to be.
        if is_unchanged:
            self.unchanged += 1
        elif not self.dry_run:
            (self.target_dir / f"{stem}.md").write_text(markdown, encoding="utf-8")

        self.report.keep()
        row = {
            "document_id": document_id,
            "state": "unchanged" if is_unchanged else "written",
            "source": self.source,
            "url": url,
            "license": license_string,
            "cancer_type": cancer_type or classify_cancer_type(body[:4000]),
            "words": words,
            "content_hash": content_hash[:16],
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if extra:
            row.update(extra)
        self.rows.append(row)
        return True

    def _merge_with_existing(self, path: Path) -> list[dict[str, Any]]:
        """This run's rows, plus kept rows for documents it did not revisit.

        THE MANIFEST DESCRIBES THE CORPUS ON DISK, NOT THE LAST RUN. Without
        this, a partial re-fetch silently destroyed the provenance of every
        document it did not touch: re-fetching 315 contaminated PDQ documents
        replaced a 316-row manifest with a 131-row one, and 185 documents on
        disk were left with no manifest row at all. The documents still
        carried their own `> Source:` header, so nothing was unattributable -
        but the manifest is what the corpus report and the integrity test read,
        and it was wrong about 185 documents.

        A row is kept only if its document is still on disk, so a manifest
        cannot accumulate rows for files that have been deleted. The row's
        `state` becomes "carried_over" so it is never mistaken for something
        this run verified.
        """
        if self.dry_run or not path.exists():
            return list(self.rows)

        try:
            previous = json.loads(path.read_text(encoding="utf-8")).get("documents", [])
        except (OSError, ValueError, AttributeError):
            # A corrupt manifest must not take the fetch down with it; this
            # run's rows are still better than nothing.
            return list(self.rows)

        seen = {row.get("document_id") for row in self.rows}
        carried: list[dict[str, Any]] = []
        for row in previous:
            document_id = row.get("document_id")
            if not document_id or document_id in seen:
                continue
            tier, _, stem = str(document_id).partition("/")
            if not (CONFIG.documents_dir / tier / f"{stem}.md").exists():
                continue
            carried.append({**row, "state": "carried_over"})
        return list(self.rows) + carried

    def save_manifest(self, extra: dict[str, Any] | None = None) -> Path:
        """Write data/manifests/<tier>__<source>.json.

        A dry run still returns the path it WOULD write, so the caller can
        print it, but creates neither the file nor the directory - a --dry-run
        that leaves a directory behind is a --dry-run that cannot be trusted
        about anything else it claims not to have done.
        """
        path = MANIFEST_DIR / f"{self.tier}__{self.source}.json"
        if not self.dry_run:
            MANIFEST_DIR.mkdir(parents=True, exist_ok=True)

        rows = self._merge_with_existing(path)
        payload = {
            "source": self.source,
            "tier": self.tier,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "filters": {
                "min_words": self.min_words,
                "require_english": self.require_english,
                "require_oncology": self.require_oncology,
                "license_whitelist": list(REUSE_PERMITTING_LICENSES),
            },
            "quality": self.report.to_dict(),
            "already_on_disk_unchanged": self.unchanged,
            "documents": rows,
            "rows_this_run": len(self.rows),
        }
        if extra:
            payload.update(extra)
        if not self.dry_run:
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path


# --------------------------------------------------------------------------
# Markdown assembly
# --------------------------------------------------------------------------
def provenance_header(
    title: str,
    url: str,
    lines: Iterable[str],
) -> str:
    """Build the H1 + `> ...` stanza every document in this corpus opens with.

    The `> Source:` line is parsed back out by ingestion.py into the chunk's
    source_url, so it must stay exactly this shape. The rest of the stanza is
    free text for a human reading the file.
    """
    out = [f"# {title}", "", f"> Source: {url}"]
    out.extend(f"> {line}" for line in lines)
    out.append("")
    return "\n".join(out) + "\n"


def slugify(text: str, max_length: int = 70) -> str:
    """Filename-safe stem. Not unique on its own - callers append an id."""
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:max_length].rstrip("_") or "untitled"


def truncate_words(text: str, max_words: int) -> tuple[str, bool]:
    """Trim to a word budget on a paragraph boundary where possible."""
    words = text.split()
    if len(words) <= max_words:
        return text, False
    paragraphs = text.split("\n\n")
    kept: list[str] = []
    used = 0
    for paragraph in paragraphs:
        count = len(paragraph.split())
        if used + count > max_words and kept:
            break
        kept.append(paragraph)
        used += count
        if used >= max_words:
            break
    if not kept:
        return " ".join(words[:max_words]), True
    return "\n\n".join(kept), True


def balanced_quota(total: int, buckets: int) -> list[int]:
    """Split `total` across `buckets` as evenly as integers allow."""
    base, remainder = divmod(total, buckets)
    return [base + (1 if i < remainder else 0) for i in range(buckets)]


def progress(label: str, done: int, total: int, every: int = 50) -> None:
    """Coarse progress line. These fetches run for tens of minutes."""
    if done % every == 0 or done == total:
        logger.info("%s: %d/%d", label, done, total)
