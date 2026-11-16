"""
Regenerate a cleaned document from its cached RAW download.

Fixing a cleaner is only provable if the cleaner can be re-run on the same raw
input and the result compared with what is stored. `regenerate` does that for
the sources whose pipeline is a pure function of one cached download:

  dailymed   SPL XML  -> parse_spl_xml -> to_markdown_document(max_words=4000)
  wikipedia  revision -> to_markdown_document(max_words from the header)

The reproducibility baseline (`scripts/reclean_corpus.py --verify` run BEFORE a
cleaner is changed) shows how many stored documents the unchanged cleaner
regenerates byte for byte. Only those can be re-cleaned with confidence.
"""

from __future__ import annotations

import json
import re

from .corpus_lint import Doc
from .corpus_raw import read_cached


def regenerate(doc: Doc) -> str | None:
    """The document as the CURRENT cleaner would write it, or None if not possible."""
    row = doc.row or {}
    if doc.source == "dailymed":
        from .dailymed_cleaner import SPLParseError, parse_spl_xml, to_markdown_document

        raw = read_cached("dailymed", f"spl__{row.get('set_id')}")
        if not raw:
            return None
        try:
            label = parse_spl_xml(raw, row["set_id"], doc.title)
        except SPLParseError:
            return None
        return to_markdown_document(label, max_words=4000)

    if doc.source == "wikipedia":
        from .wikipedia_cleaner import to_markdown_document

        raw = read_cached("wikipedia", f"revision__{row.get('revision_id')}")
        if not raw:
            return None
        data = json.loads(raw.decode("utf-8"))
        match = re.search(r"trimmed to ~(\d+) words", doc.header)
        max_words = int(match.group(1)) if match else 1300
        filters: tuple[str, ...] = ()
        try:
            import importlib.util
            from pathlib import Path

            from .config import CONFIG

            spec = importlib.util.spec_from_file_location(
                "fetch_wikipedia", Path(CONFIG.project_root) / "scripts" / "fetch_wikipedia.py")
            module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
            spec.loader.exec_module(module)  # type: ignore[union-attr]
            if data.get("title") in module.DEFAULT_TITLES:
                filters = module.ONCOLOGY_OFF_TOPIC_SENTENCES
        except Exception:  # noqa: BLE001
            pass
        return to_markdown_document(
            title=data["title"], url=data["url"], wikitext=data["wikitext"], max_words=max_words,
            revision_id=data.get("revid"), sentence_filters=filters)
    return None
