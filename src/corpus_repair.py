"""
Lossless, REMOVAL-ONLY repairs for cleaned documents.

Every function here either removes text that is on an approved list or matches an
approved pattern, or rewrites an encoding artefact. None inserts a word. Because
every word of the stored text already exists in the raw download (checked by
corpus_lint's preservation class), a removal-only repair cannot make the result
contain a word the raw lacks; `tests/test_corpus_repair.py` pins that, and
`scripts/reclean_corpus.py` re-checks it on the whole corpus.

THE CLAIM GUARD. A line or block is never removed if it carries a number, a drug
name, a gene or biomarker symbol or a stage: those are claims, and only text that
cannot carry one may go.

Called from each cleaner's `to_markdown_document`, so a freshly fetched document
is already repaired; the same function is applied to documents already on disk
for the sources whose raw text cannot be regenerated.
"""

from __future__ import annotations

import html
import re

from .answer_verifier import drugs_in, stages_in, symbols

_CLAIM_DIGIT = re.compile(r"\d")


# Publisher and agency acronyms that the symbol pattern reads as gene symbols but
# that name an organisation, not a biomarker. Nothing else is exempt.
SAFE_ACRONYMS = frozenset({"NIH", "NCI", "PDQ", "FDA", "US", "USA", "PDF", "HTML", "URL", "DOI", "AI"})


def carries_claim(text: str) -> bool:
    """True if `text` has a number, a drug, a gene/biomarker symbol or a stage."""
    syms = [s for s in symbols(text) if s not in SAFE_ACRONYMS]
    return bool(_CLAIM_DIGIT.search(text) or drugs_in(text) or syms or stages_in(text))


def family_of(markdown: str) -> str:
    """Which family a document belongs to, from its own provenance header."""
    head = "\n".join(markdown.split("\n")[:14]).lower()
    if "not a pdq summary" in head:
        return "nci_page"
    if "nci pdq(r)" in head:
        return "pdq"
    if "medlineplus" in head:
        return "medlineplus"
    if "europe pmc" in head:
        return "europepmc"
    if "clinicaltrials.gov" in head:
        return "clinicaltrials"
    if "dailymed" in head or "structured product labeling" in head:
        return "dailymed"
    if "wikipedia" in head:
        return "wikipedia"
    return "other"


# ------------------------------------------------------------------ headings
_HEADING = re.compile(r"^(#{1,6})\s+\S")


def drop_empty_headings(markdown: str) -> str:
    """Remove a heading with nothing under it (end of document, or the next
    heading is at the same or a higher level). Repeats until stable, because
    removing one can leave its parent empty.

    Only heading lines are removed: no body text, so no claim can go.
    """
    lines = markdown.split("\n")
    for _ in range(8):
        drop: set[int] = set()
        for i, line in enumerate(lines):
            m = _HEADING.match(line)
            if not m or i == 0:           # line 0 is the document title
                continue
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            nxt = _HEADING.match(lines[j]) if j < len(lines) else None
            if j >= len(lines) or (nxt and len(nxt.group(1)) <= len(m.group(1))):
                drop.add(i)
        if not drop:
            break
        lines = [line for i, line in enumerate(lines) if i not in drop]
    return "\n".join(lines)


# ------------------------------------------------------------------- dailymed
#   (see)              [see]   [see,]   [see, and]   [see,),]    - link text removed
#   [see, and.         [seeand<newline>   [see,<newline>        - and the bracket never closed
# NOT matched: `[see, Dosage and Administration, ...]` - a reference that still names
# its targets is a real reference.
DANGLING_SEE_RE = re.compile(
    r"[ \t]*(?:\(\s*see\s*[,;]?\s*\)"
    r"|\[\s*see(?:and|or)?(?:[\s,;]|\band\b|\bor\b)*[)\],;]*(?:\]|(?=[.\n]|$)))",
    re.IGNORECASE | re.MULTILINE,
)
_DANGLING_SEE = DANGLING_SEE_RE


def remove_dangling_cross_references(text: str) -> str:
    """`(see)`, `[see]`, `[see,]`: what is left of a cross-reference once its link
    text has been dropped. The word `see` and the brackets go; nothing else."""
    return _DANGLING_SEE.sub("", text)


# ------------------------------------------------------- damaged units in the raw
# `mg/m 2` and `x 10 9/L` typed with a space and no tag: the RAW is damaged here, so
# the cleaned text is repaired. The exponent of ten is written `10^9` so it cannot
# be read as 109.
_LOST_M2 = re.compile(r"(?<=[A-Za-z]/m) (?=[23](?!\d))")
_LOST_EXP10 = re.compile(r"(?<![\d.,])10 ([3-9])(?=\s?/\s?(?:L|µL|μL|mm3|mm\b|mL))")


def repair_units(text: str) -> str:
    return _LOST_EXP10.sub(r"10^\1", _LOST_M2.sub("", text))


# ------------------------------------------------------------ registry text
_ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|nbsp|#\d{2,5}|#x[0-9a-fA-F]{2,4});")
_ESCAPED_COMPARATOR = re.compile(r"\\([<>\"'])")


def unescape_registry_text(text: str) -> str:
    """Decode HTML entities that the registry left encoded (`&gt;`, `&#34;`, and
    the double-encoded `&amp;#39;`) and drop the markdown backslash in front of a
    comparison sign (`\\>18` -> `>18`). Entities are decoded at most three times."""
    for _ in range(3):
        if not _ENTITY.search(text):
            break
        text = html.unescape(text)
    return _ESCAPED_COMPARATOR.sub(r"\1", text)


# ---------------------------------------------------------------- boilerplate
_PDQ_GO_TO = re.compile(r"^[ \t]*Go to (?:Health Professional|Patient) Version[ \t]*$", re.IGNORECASE)
_PDQ_LEARN_MORE = re.compile(r"^[ \t]*Learn more about .{3,520}[.)][ \t]*$", re.IGNORECASE)
_PDQ_OTHER = re.compile(r"^[ \t]*Other PDQ summaries (?:containing information related to|on)\b", re.IGNORECASE)
_MEDLINE_BANNER = re.compile(r"^[ \t]*NIH: National Cancer Institute[ \t]*$")
_ORPHAN_SOURCE = re.compile(r"^[ \t]*Source:[ \t]*$")
_PMC_DROP_SECTIONS = ("publisher's note", "publisher’s note", "generative ai statement")
_BULLET = re.compile(r"^[ \t]*[-*]\s+\S")


def _remove_lines(lines: list[str], pattern: re.Pattern) -> list[str]:
    out = []
    for line in lines:
        if pattern.match(line) and not carries_claim(line):
            continue
        out.append(line)
    return out


def _remove_other_pdq_summaries(lines: list[str]) -> list[str]:
    """`Other PDQ summaries ... include:` plus the bullet list of titles that
    follows it (titles carry no claim; the guard checks)."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        if _PDQ_OTHER.match(lines[i]):
            block = [lines[i]]
            j = i + 1
            if lines[i].rstrip().endswith(":"):
                while j < len(lines) and (not lines[j].strip() or _BULLET.match(lines[j])):
                    if not lines[j].strip() and (j + 1 >= len(lines) or not _BULLET.match(lines[j + 1])):
                        break
                    block.append(lines[j])
                    j += 1
            if not carries_claim("\n".join(block)):
                i = j
                continue
        out.append(lines[i])
        i += 1
    return out


def _drop_sections(markdown: str, titles: tuple[str, ...]) -> str:
    lines = markdown.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _HEADING.match(lines[i])
        if m and lines[i].lstrip("#").strip().lower() in titles:
            level = len(m.group(1))
            j = i + 1
            while j < len(lines):
                n = _HEADING.match(lines[j])
                if n and len(n.group(1)) <= level:
                    break
                j += 1
            if not carries_claim("\n".join(lines[i + 1:j])):
                i = j
                continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def fix_pdq_version_label(markdown: str) -> str:
    """The header of a patient-version page said `health professional version`
    when the page's own title says `Patient Version`. Make the header agree with
    the title. Only the header line changes."""
    lines = markdown.split("\n")
    if not lines or not re.search(r"-\s*Patient Version\s*$", lines[0]):
        return markdown
    for i, line in enumerate(lines[:12]):
        if line.startswith("> NCI PDQ(R)") and "health professional version" in line:
            lines[i] = line.replace("health professional version", "patient version", 1)
    return "\n".join(lines)


# ------------------------------------------------------------------ the entry
def repair_markdown(markdown: str) -> str:
    """Apply every approved repair for this document's family. Idempotent."""
    family = family_of(markdown)
    text = markdown
    if family == "dailymed":
        text = remove_dangling_cross_references(text)
    elif family == "clinicaltrials":
        text = unescape_registry_text(text)
    elif family in ("pdq", "nci_page"):
        text = fix_pdq_version_label(text)
        lines = text.split("\n")
        lines = _remove_lines(lines, _PDQ_GO_TO)
        lines = _remove_lines(lines, _PDQ_LEARN_MORE)
        lines = _remove_other_pdq_summaries(lines)
        text = "\n".join(lines)
    elif family == "medlineplus":
        text = "\n".join(_remove_lines(text.split("\n"), _MEDLINE_BANNER))
    elif family == "europepmc":
        text = _drop_sections(text, _PMC_DROP_SECTIONS)
        text = remove_dangling_cross_references(text)
        text = re.sub(r"[ \t]*If you identify any issues, please contact us\.", "", text)
    elif family == "wikipedia":
        text = "\n".join(_remove_lines(text.split("\n"), _ORPHAN_SOURCE))
    text = repair_units(text)
    text = drop_empty_headings(text)
    return re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"
