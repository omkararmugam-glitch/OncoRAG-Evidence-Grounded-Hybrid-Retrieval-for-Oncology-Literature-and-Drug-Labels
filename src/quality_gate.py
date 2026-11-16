"""
The ingestion quality gate: corpus_lint's findings turned into a build decision.

A build FAILS if

  * any document carries mojibake or a replacement character, unless the document
    is on the reviewed list of defects that come from the SOURCE
    (docs/quality/accepted_source_defects.json), each with its reason;
  * the boilerplate rate of any source exceeds MAX_BOILERPLATE_RATE;
  * content-word preservation fails: a cleaned document contains a word the raw
    text does not (reviewed exceptions only);
  * a lost superscript, a dangling cross-reference or a heading with no body
    appears at all (each is a regression: the cleaners no longer produce them).

A check that CANNOT run (the raw cache is absent, as in CI) is reported as
SKIPPED, never as passed.

The limits are constants here, overridable by environment variable, so a
tightened limit is a one-line change that shows up in review.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .config import CONFIG
from .corpus_lint import (
    Corpus,
    detect_boilerplate,
    detect_encoding,
    detect_structure,
    detect_unit_spacing,
    detect_word_damage,
    preservation,
)

ACCEPTED_PATH = Path(CONFIG.project_root) / "docs" / "quality" / "accepted_source_defects.json"


def _limit(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


MAX_BOILERPLATE_RATE = _limit("QUALITY_MAX_BOILERPLATE_RATE", 0.01)     # documents with a hit / documents
MAX_PRESERVATION_DOCS = int(_limit("QUALITY_MAX_PRESERVATION_DOCS", 0))
MAX_LOST_SUPERSCRIPT_DOCS = int(_limit("QUALITY_MAX_LOST_SUPERSCRIPT_DOCS", 0))
MAX_EMPTY_HEADINGS = int(_limit("QUALITY_MAX_EMPTY_HEADINGS", 0))
MAX_DANGLING_XREF = int(_limit("QUALITY_MAX_DANGLING_XREF", 0))

BOILERPLATE_KINDS = {"go_to_version", "learn_more", "other_pdq_summaries", "nci_banner", "pdq_contact_us", "source_line"}
SUPERSCRIPT_KINDS = {"lost_superscript_m2", "lost_superscript_m2_glued", "lost_exponent_10"}


@dataclass
class Check:
    name: str
    status: str            # PASS | FAIL | SKIPPED
    detail: str
    offenders: list[str] = field(default_factory=list)


@dataclass
class GateResult:
    checks: list[Check]

    @property
    def passed(self) -> bool:
        return all(c.status != "FAIL" for c in self.checks)

    def summary(self) -> str:
        lines = ["=" * 74, "  CORPUS QUALITY GATE  " + ("PASSED" if self.passed else "FAILED"), "=" * 74]
        for c in self.checks:
            lines.append(f"  [{c.status:^7}] {c.name}: {c.detail}")
            for o in c.offenders[:5]:
                lines.append(f"              - {o}")
            if len(c.offenders) > 5:
                lines.append(f"              ... and {len(c.offenders) - 5} more")
        lines.append("=" * 74)
        return "\n".join(lines)


def load_accepted() -> dict[str, dict]:
    if not ACCEPTED_PATH.exists():
        return {}
    rows = json.loads(ACCEPTED_PATH.read_text(encoding="utf-8")).get("accepted", [])
    return {f"{r['doc_id']}::{r['kind']}": r for r in rows}


def run_gate(corpus: Corpus, *, accepted: dict[str, dict] | None = None, check_preservation: bool = True) -> GateResult:
    accepted = load_accepted() if accepted is None else accepted
    checks: list[Check] = []
    docs_by_source: dict[str, int] = {}
    for d in corpus.docs:
        docs_by_source[d.source] = docs_by_source.get(d.source, 0) + 1

    # 1. mojibake / replacement characters
    enc = detect_encoding(corpus)
    bad = [h for h in enc.hits if h.kind in ("mojibake", "replacement_char")
           and f"{h.doc_id}::{h.kind}" not in accepted]
    ok_accepted = sum(1 for h in enc.hits if h.kind in ("mojibake", "replacement_char")
                      and f"{h.doc_id}::{h.kind}" in accepted)
    checks.append(Check("no mojibake", "FAIL" if bad else "PASS",
                        f"{len({h.doc_id for h in bad})} documents carry mojibake or U+FFFD "
                        f"({ok_accepted} hits on documents with a reviewed source defect)",
                        sorted({h.doc_id for h in bad})))

    # 2. boilerplate rate per source
    bp = detect_boilerplate(corpus)
    per_source: dict[str, set[str]] = {}
    for h in bp.hits:
        if h.kind in BOILERPLATE_KINDS:
            per_source.setdefault(h.source, set()).add(h.doc_id)
    over = [f"{s}: {len(ids)}/{docs_by_source[s]} = {len(ids) / docs_by_source[s]:.1%}"
            for s, ids in per_source.items() if len(ids) / max(1, docs_by_source.get(s, 1)) > MAX_BOILERPLATE_RATE]
    worst = max((len(i) / max(1, docs_by_source.get(s, 1)) for s, i in per_source.items()), default=0.0)
    checks.append(Check("boilerplate rate", "FAIL" if over else "PASS",
                        f"worst source {worst:.2%} (limit {MAX_BOILERPLATE_RATE:.2%})", over))

    # 3. unit superscripts, dangling references, empty headings
    unit = detect_unit_spacing(corpus)
    sup_docs = sorted({h.doc_id for h in unit.hits if h.kind in SUPERSCRIPT_KINDS})
    checks.append(Check("no lost superscripts", "FAIL" if len(sup_docs) > MAX_LOST_SUPERSCRIPT_DOCS else "PASS",
                        f"{len(sup_docs)} documents (limit {MAX_LOST_SUPERSCRIPT_DOCS})", sup_docs))
    wd = detect_word_damage(corpus)
    xref = [h.doc_id for h in wd.hits if h.kind == "dangling_cross_reference"]
    checks.append(Check("no dangling cross-references", "FAIL" if len(xref) > MAX_DANGLING_XREF else "PASS",
                        f"{len(xref)} occurrences (limit {MAX_DANGLING_XREF})", sorted(set(xref))))
    st = detect_structure(corpus)
    empty = [h.doc_id for h in st.hits if h.kind == "heading_without_content"]
    checks.append(Check("no empty headings", "FAIL" if len(empty) > MAX_EMPTY_HEADINGS else "PASS",
                        f"{len(empty)} headings with no body (limit {MAX_EMPTY_HEADINGS})", sorted(set(empty))))

    # 4. content-word preservation (needs the raw cache)
    if not check_preservation:
        checks.append(Check("content-word preservation", "SKIPPED", "not requested"))
    else:
        pres = preservation(corpus)
        located = sum(pres.notes.get("located_by_source", {}).values())
        if located == 0:
            checks.append(Check("content-word preservation", "SKIPPED",
                                "no raw downloads found (data/cache is absent); this check did NOT run"))
        else:
            offenders = [h for h in pres.hits if f"{h.doc_id}::suspect_inserted_words" not in accepted]
            checks.append(Check(
                "content-word preservation", "FAIL" if len(offenders) > MAX_PRESERVATION_DOCS else "PASS",
                f"{located:,} documents compared with their raw text; {len(offenders)} contain a word the raw lacks "
                f"(limit {MAX_PRESERVATION_DOCS})", [f"{h.doc_id}: {h.example}" for h in offenders]))
    return GateResult(checks)
