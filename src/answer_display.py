"""
Display-time restructuring of an answer. The stored/returned `answer_markdown`
is never touched; this builds a SEPARATE display text and says exactly what it
did.

Three things, each one a request:

  1. CLOSING NOTICES go where they are needed, before `## Sources`. The notice
     lines are the exact strings the pipeline enforces (src.llm_provider). A
     notice is attached to the section whose cited content needs it, not stacked
     at the very end. The treatment notice is attached only where clinical
     reference, or patient material about treatment, is cited. A notice whose
     content is not cited is not shown; each omission is recorded.
  2. TIER HEADINGS are labelled from the cited documents' source types
     ("Clinical Reference (FDA drug label)"), never a fixed string that names a
     source the section does not contain.
  3. Nothing else changes. `restructure` is checked by tests to insert no word
     and to leave every non-notice, non-heading line identical.

A notice's text is never edited, only moved or left out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .llm_provider import (
    LEGAL_DISCLAIMER,
    ONCOLOGY_DISCLAIMER,
    RESEARCH_DISCLAIMER,
    TRIALS_DISCLAIMER,
)
from .config import TIER_LABELS
from .source_labels import SOURCE_TYPE_LABELS, infer_source_type
from .tier_selection import TIER_HEADINGS

# Which tiers a notice speaks about, and whether content in that tier needs it.
NOTICES: list[tuple[str, str, tuple[str, ...]]] = [
    ("treatment", ONCOLOGY_DISCLAIMER, ("clinical_reference", "patient_facing")),
    ("research", RESEARCH_DISCLAIMER, ("research_literature",)),
    ("trial_records", TRIALS_DISCLAIMER, ("clinical_trials",)),
    ("legal", LEGAL_DISCLAIMER, ("legal_reference", "legal_case_law")),
]

# Section headings that mark the content as being ABOUT treatment. Read from the
# cited chunk's own section path, not guessed from its prose.
_TREATMENT_SECTION = re.compile(
    r"treat|therap|dosag|dose|administration|regimen|surg|chemo|radiat|drug interactions|"
    r"adverse reactions|indications", re.IGNORECASE)

# Source-type words come from src/source_labels.py (metadata first, documented fallback second).


@dataclass
class Notice:
    kind: str
    text: str
    attached_to: str | None       # the section heading it now follows, or None
    placement: str                # "end_of_section" | "before_sources" | "omitted"
    reason: str


@dataclass
class Display:
    markdown: str
    notices: list[Notice] = field(default_factory=list)
    heading_labels: dict[str, str] = field(default_factory=dict)   # old heading -> new heading


def _label_for(tier: str, source_types: set[str], version_hint: str) -> str | None:
    base = TIER_HEADINGS.get(tier)
    # Only tiers that really mix source types are relabelled. Trials and research
    # always hold one kind of source, so their fixed headings are already true.
    if tier not in ("clinical_reference", "patient_facing") or not base or not source_types:
        return None
    name = base.split(" (")[0]
    parts = [SOURCE_TYPE_LABELS[st] for st in sorted(source_types) if st in SOURCE_TYPE_LABELS]
    if not parts:
        return None
    return f"{name} ({' and '.join(parts)})"


def _types_of(blocks: list[dict], source_types: dict[str, str | None]) -> dict[str, set[str]]:
    """tier -> source types of the documents cited in it, from metadata (or the stated fallback)."""
    out: dict[str, set[str]] = {}
    for b in blocks:
        kind = source_types.get(b["document_id"]) or infer_source_type(b["document_id"], b["source_tier"])
        if kind:
            out.setdefault(b["source_tier"], set()).add(kind)
    return out


_SOURCE_GROUP_NAMES = {label: tier for tier, label in TIER_LABELS.items()}


def relabel_source_groups(markdown: str, blocks: list[dict], source_types: dict[str, str | None]) -> str:
    """Rename each `**group**` heading under `## Sources` by the source types of the
    documents listed beneath it, so an FDA label is never filed under "PDQ"."""
    by_number = {b.get("number"): b for b in blocks if b.get("number") is not None}
    lines = markdown.split("\n")
    in_sources = False
    group_at: int | None = None
    kinds: set[str] = set()

    def flush() -> None:
        if group_at is not None and kinds:
            lines[group_at] = "**" + " and ".join(SOURCE_TYPE_LABELS[k] for k in sorted(kinds)) + "**"

    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"##\s+Sources?\s*$", stripped, re.IGNORECASE):
            in_sources, group_at, kinds = True, None, set()
            continue
        if stripped.startswith("## ") and in_sources:
            flush()
            in_sources, group_at = False, None
            continue
        if not in_sources:
            continue
        match = re.fullmatch(r"\*\*(.+)\*\*", stripped)
        if match and match.group(1) in _SOURCE_GROUP_NAMES:
            flush()
            group_at, kinds = i, set()
            continue
        item = re.match(r"-\s*\[(\d+)\]", stripped)
        if item and group_at is not None:
            block = by_number.get(int(item.group(1)))
            if block:
                kind = source_types.get(block["document_id"]) or infer_source_type(block["document_id"], block["source_tier"])
                if kind in SOURCE_TYPE_LABELS:
                    kinds.add(kind)
    flush()
    return "\n".join(lines)


def _segments(text: str) -> list[str]:
    return [p for p in re.split(r"^(?=## )", text, flags=re.M) if p != ""]


def _heading(segment: str) -> str | None:
    m = re.match(r"## (.+?)\s*$", segment.split("\n", 1)[0])
    return m.group(1).strip() if m else None


def restructure(answer: str, blocks: list[dict], sections: list[str], source_types: dict[str, str | None]) -> Display:
    """`blocks`: context blocks as dicts (source_tier, document_id, section, ...).
    `sections`: tiers that earned a section. `source_types`: document_id -> type."""
    if not answer.strip():
        return Display(answer)
    notices: list[Notice] = []
    text = answer

    # 1. pull the exact notice lines out of the text
    found: dict[str, str] = {}
    for kind, line, _tiers in NOTICES:
        pattern = re.compile(r"^[ \t]*" + re.escape(line) + r"[ \t]*\n?", re.M)
        if pattern.search(text):
            found[kind] = line
            text = pattern.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    segments = _segments(text)
    headings = [_heading(s) for s in segments]

    # 2. label tier headings from the cited documents
    labels: dict[str, str] = {}
    by_tier: dict[str, list[dict]] = {}
    for b in blocks:
        by_tier.setdefault(b["source_tier"], []).append(b)
    for i, h in enumerate(headings):
        if h is None:
            continue
        for tier, fixed in TIER_HEADINGS.items():
            if h == fixed and tier in by_tier:
                types = _types_of(by_tier[tier], source_types).get(tier, set())
                new = _label_for(tier, types, "")
                if new and new != h:
                    segments[i] = segments[i].replace(f"## {h}", f"## {new}", 1)
                    labels[h] = new
                    headings[i] = new

    def needed(kind: str, tiers: tuple[str, ...]) -> list[str]:
        out = []
        for tier in tiers:
            cited = by_tier.get(tier, [])
            if not cited:
                continue
            if kind == "treatment" and tier == "patient_facing" and not any(
                    _TREATMENT_SECTION.search(b.get("section", "")) for b in cited):
                continue
            out.append(tier)
        return out

    # 3. place each notice
    sources_idx = next((i for i, h in enumerate(headings) if h and re.match(r"(?i)sources?$", h)), None)
    for kind, line, tiers in NOTICES:
        if kind not in found:
            continue
        need = needed(kind, tiers)
        if not need:
            notices.append(Notice(kind, line, None, "omitted",
                                  "no cited content of the kind this notice speaks about"))
            continue
        target = None
        for i in range(len(segments) - 1, -1, -1):
            h = headings[i]
            if h and any(TIER_HEADINGS.get(t, "").split(" (")[0] == h.split(" (")[0] for t in need):
                target = i
                break
        body = segments[target].rstrip("\n") + "\n\n" + line + "\n\n" if target is not None else None
        if target is not None:
            segments[target] = body  # type: ignore[assignment]
            notices.append(Notice(kind, line, headings[target], "end_of_section", ""))
        else:
            notice_block = line + "\n\n"
            if sources_idx is not None:
                segments[sources_idx] = notice_block + segments[sources_idx]
                notices.append(Notice(kind, line, None, "before_sources", "no section of its own"))
            else:
                segments.append(notice_block)
                headings.append(None)          # keep the two lists the same length for the next notice
                notices.append(Notice(kind, line, None, "before_sources", "no sources list; placed last"))

    out = "".join(segments)
    out = re.sub(r"\n{3,}", "\n\n", out).rstrip() + "\n"
    out = relabel_source_groups(out, blocks, source_types)
    return Display(out, notices, labels)
