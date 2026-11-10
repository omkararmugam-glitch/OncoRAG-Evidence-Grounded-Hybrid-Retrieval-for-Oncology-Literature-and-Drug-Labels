"""
Backfill the raw wikitext for the Wikipedia tier into data/cache/wikipedia/.

WHY THIS IS NEEDED. Every other fetcher in this project goes through
`CachedSession`, which keeps the raw bytes it downloaded. `fetch_wikipedia.py`
predates that machinery and uses a bare `requests.Session`, so the wikitext of
all 254 articles was parsed and discarded. The consequence only became visible
under the fidelity audit: the one tier whose cleaner does the most aggressive
transform - wikitext to markdown, with nested template removal - is the one
tier whose output could not be compared against its input.

WHY THE BACKFILL IS EXACT RATHER THAN APPROXIMATE. Re-fetching an article by
title would fetch TODAY's article, and comparing a document cleaned months ago
against today's text would report every intervening edit as extraction damage.
Each document records its `Wikipedia revision id`, and the MediaWiki API will
serve that exact revision, so what lands in the cache is byte-for-byte the
input the cleaner actually saw.

Articles are requested in batches of 20 by revision id. A 429 is waited out
rather than retried immediately, for the reason the fetcher documents: asking
for 254 articles at once got 41 of 51 batches rate-limited.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.fidelity import cache_path, load_cleaned  # noqa: E402
from src.logging_config import get_logger  # noqa: E402

logger = get_logger(__name__)

API_URL = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "ClinicalRAG-demo/1.0 (educational student project; hybrid RAG evaluation)"
SOURCE = "wikipedia"
BATCH = 20
MAX_RETRIES = 5

_REVID_RE = re.compile(r"revision id:\s*(\d+)", re.IGNORECASE)


def wanted_revisions() -> dict[str, str]:
    """{revision id: document name} for every Wikipedia-tier document."""
    directory = CONFIG.project_root / "data" / "documents" / "wikipedia_general"
    out: dict[str, str] = {}
    for path in sorted(directory.glob("*.md")):
        doc = load_cleaned(path)
        for entry in doc.provenance:
            match = _REVID_RE.search(entry)
            if match:
                out[match.group(1)] = path.name
                break
        else:
            logger.warning("%s records no revision id; cannot backfill it.", path.name)
    return out


def fetch_batch(session: requests.Session, revids: list[str]) -> dict[str, dict]:
    params = {
        "action": "query",
        "prop": "revisions|info",
        "rvprop": "content|ids|timestamp",
        "rvslots": "main",
        "revids": "|".join(revids),
        "format": "json",
        "formatversion": "2",
        "inprop": "url",
    }
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(API_URL, params=params, timeout=90)
        except requests.RequestException as exc:
            if attempt == MAX_RETRIES:
                raise
            wait = min(8.0 * attempt, 60.0)
            logger.warning("connection failed (%s); waiting %.0fs.",
                           type(exc).__name__, wait)
            time.sleep(wait)
            continue
        if response.status_code == 200:
            break
        if response.status_code in (429, 500, 502, 503, 504):
            retry_after = response.headers.get("Retry-After")
            try:
                wait = float(retry_after) if retry_after else min(5.0 * attempt, 60.0)
            except ValueError:
                wait = min(5.0 * attempt, 60.0)
            logger.warning("HTTP %s; waiting %.0fs (attempt %d/%d).",
                           response.status_code, wait, attempt, MAX_RETRIES)
            time.sleep(wait)
            continue
        response.raise_for_status()
    else:
        raise RuntimeError(f"gave up on batch starting {revids[0]}")

    payload = response.json()
    found: dict[str, dict] = {}
    for page in (payload.get("query") or {}).get("pages") or []:
        for revision in page.get("revisions") or []:
            revid = str(revision.get("revid"))
            content = ((revision.get("slots") or {}).get("main") or {}).get("content")
            if content is None:
                continue
            found[revid] = {
                "revid": revid,
                "pageid": page.get("pageid"),
                "title": page.get("title"),
                "url": page.get("fullurl"),
                "timestamp": revision.get("timestamp"),
                "wikitext": content,
            }
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", type=float, default=1.0,
                        help="seconds between batches (default 1.0)")
    parser.add_argument("--refresh", action="store_true",
                        help="re-download revisions already cached")
    args = parser.parse_args()

    revisions = wanted_revisions()
    logger.info("%d Wikipedia documents record a revision id.", len(revisions))

    todo = [
        revid for revid in revisions
        if args.refresh or not cache_path(SOURCE, f"revision__{revid}").exists()
    ]
    logger.info("%d revisions to fetch (%d already cached).",
                len(todo), len(revisions) - len(todo))
    if not todo:
        return 0

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    stored = 0
    missing: list[str] = []
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        found = fetch_batch(session, batch)
        for revid in batch:
            record = found.get(revid)
            if record is None:
                missing.append(f"{revid} ({revisions[revid]})")
                continue
            path = cache_path(SOURCE, f"revision__{revid}")
            path.parent.mkdir(parents=True, exist_ok=True)
            import gzip
            path.write_bytes(gzip.compress(
                json.dumps(record, ensure_ascii=False).encode("utf-8"),
                compresslevel=6,
            ))
            stored += 1
        logger.info("stored %d/%d", stored, len(todo))
        time.sleep(args.delay)

    print(f"stored={stored}  missing={len(missing)}")
    for entry in missing[:20]:
        print(f"  MISSING {entry}")
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
