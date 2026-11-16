"""Apply re-cleaning and text-level repairs to the stored corpus, with a change report."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .config import CONFIG
from .corpus_lint import Corpus
from .corpus_raw import words
from .corpus_repair import repair_markdown
from .reclean import regenerate

RESULTS = Path(CONFIG.project_root) / "evaluation" / "results"
REGEN_SOURCES = {"dailymed", "wikipedia"}


def apply_changes(*, apply: bool, repair_text: bool, sources: set[str], write: bool = True) -> int:
    corpus = Corpus.load(with_chunks=False)
    per_source: dict[str, Counter] = defaultdict(Counter)
    removed_words: dict[str, Counter] = defaultdict(Counter)
    inserted_words: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, list] = defaultdict(list)
    changed: list[tuple[Path, str]] = []

    for doc in corpus.docs:
        new = doc.text
        reason = []
        if apply and doc.source in REGEN_SOURCES and doc.source in sources:
            regenerated = regenerate(doc)
            if regenerated is not None and regenerated != new:
                new = regenerated
                reason.append("regenerated")
        if repair_text:
            repaired = repair_markdown(new)
            if repaired != new:
                new = repaired
                reason.append("text_repair")
        per_source[doc.source]["documents"] += 1
        if new == doc.text:
            continue
        old_c, new_c = Counter(words(doc.text)), Counter(words(new))
        per_source[doc.source]["changed"] += 1
        for r in reason:
            per_source[doc.source][r] += 1
        removed_words[doc.source].update(old_c - new_c)
        inserted_words[doc.source].update(new_c - old_c)
        if len(examples[doc.source]) < 3:
            examples[doc.source].append({"doc": doc.doc_id, "reason": reason,
                                         "removed": list((old_c - new_c).elements())[:12],
                                         "inserted": list((new_c - old_c).elements())[:12]})
        changed.append((doc.path, new))

    report = {
        "mode": {"apply": apply, "repair_text": repair_text},
        "per_source": {s: dict(c) for s, c in per_source.items()},
        "words_removed": {s: sum(c.values()) for s, c in removed_words.items()},
        "words_inserted": {s: sum(c.values()) for s, c in inserted_words.items()},
        "top_removed": {s: c.most_common(15) for s, c in removed_words.items()},
        "top_inserted": {s: c.most_common(15) for s, c in inserted_words.items()},
        "examples": dict(examples),
        "documents_changed": len(changed),
    }
    (RESULTS / ("reclean_report.json" if write else "reclean_dryrun.json")).write_text(
        json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("documents_changed", "per_source", "words_removed", "words_inserted")}, indent=1))
    if write and (apply or repair_text):
        # Write without newline translation so the bytes are exactly the text.
        for path, text in changed:
            crlf = b"\r\n" in path.read_bytes()
            data = text.replace("\n", "\r\n") if crlf else text
            path.write_bytes(data.encode("utf-8"))
        print(f"wrote {len(changed)} documents")
    return 0
