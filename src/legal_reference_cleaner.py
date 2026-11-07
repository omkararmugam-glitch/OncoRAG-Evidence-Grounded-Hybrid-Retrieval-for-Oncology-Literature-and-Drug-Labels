"""
Cleaners for the legal_reference tier: statutory text and contract clauses.

Two sources, two very different kinds of mess, one output format.

STATUTES arrive as Cornell LII pages - well-formed HTML with the statutory
hierarchy encoded in class names (`paragraph indent1`, `subparagraph indent2`,
`span.num`). The job is to throw away navigation, definition-popup links and
the enactment credit, and keep the numbered structure that makes statutory text
citable. Parsing is by regex rather than an HTML library, matching how
`wikipedia_cleaner.py` handles wikitext: the project has no HTML parser
dependency, the markup being consumed is a narrow and stable subset, and adding
BeautifulSoup to read six pages would be a poor trade.

CONTRACTS arrive as CUAD's raw EDGAR filings - fixed-width plain text, hard
wrapped at about 70 columns, with page-break artefacts scattered through the
middle of sentences and clause labels like `12.3 GOVERNING LAW.` embedded in the
paragraph stream. Reflowing that back into paragraphs is the whole job, and it
has to be done before `section_patterns.promote_inline_sections` can find the
clause labels, because a label split across two wrapped lines is not a label.
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass

# ==========================================================================
# Part A: Cornell LII statutory text
# ==========================================================================

# LII serves two different page shapes and both are needed here.
#
#   U.S. Code pages put the statute in the first tab pane; the tabs after it are
#   notes, amendments and editorial commentary, none of which is the law.
#
#   Uniform Commercial Code pages are a different template entirely - no tabs,
#   the text sits in an <article> inside #main-content, pretty-printed so that
#   newlines fall in the middle of sentences.
#
# They are tried in order and the first that matches wins, so one parser covers
# both rather than the caller having to know which kind of page it asked for.
_BODY_STRATEGIES: tuple[re.Pattern[str], ...] = (
    re.compile(r'<div class="tab-pane active".*?(?=<div class="tab-pane"|</text>)', re.S),
    re.compile(r"<article\b.*?</article>", re.S),
)
# "(Pub. L. 90-321, title VIII, Sec. 807, as added ...)" - the enactment credit.
# Real provenance, but not statutory text, and indexed as a chunk it is a wall
# of citations with no rule in it.
_SOURCE_CREDIT_RE = re.compile(r'(?is)<div class="sourceCredit".*?</div>')
# Both the opening and the closing form of every block-level tag is a paragraph
# boundary. Only using the opening form works on the U.S. Code template, where
# each subdivision opens its own <div>, and fails on the UCC template, where the
# subdivisions are sibling <p> and <li> elements.
_BLOCK_BOUNDARY_RE = re.compile(r"(?i)</?(?:div|p|br|li|h[1-6]|tr)\b[^>]*>")
_TAG_RE = re.compile(r"<[^>]+>")
# Boundary sentinel. Chosen because it cannot occur in the source HTML, so
# splitting on it cannot be confused by a newline that was already in the markup
# - which is exactly the trap the pretty-printed UCC pages set.
_BOUNDARY = "\x00"
# "15 U.S. Code Sec. 1692e - False or misleading representations"
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
# The dash must be SURROUNDED by whitespace. Without that requirement this
# splits "Section 2-314. Implied Warranty" inside the section number itself and
# emits a heading reading "Section 2 - 314. Implied Warranty".
_H1_SPLIT_RE = re.compile(
    r"^(?P<citation>.*?)\s+[-–—]\s+(?P<title>.+)$", re.S
)
# A bare enumerator on its own line, left behind by <span class="num">.
_BARE_ENUMERATOR_RE = re.compile(r"^\(?[0-9A-Za-z]{1,4}\)$")


@dataclass
class Statute:
    """One statutory section, ready to become a markdown H2."""

    citation: str    # "15 U.S. Code Section 1692e"
    title: str       # "False or misleading representations"
    body: str
    url: str

    @property
    def heading(self) -> str:
        """Heading text. The citation leads, because that is what a reader cites."""
        return f"{self.citation} - {self.title}" if self.title else self.citation

    @property
    def word_count(self) -> int:
        return len(self.body.split())


def _strip_html(fragment: str) -> str:
    """Reduce an LII fragment to one statutory paragraph per line."""
    fragment = _SOURCE_CREDIT_RE.sub("", fragment)
    fragment = _BLOCK_BOUNDARY_RE.sub(_BOUNDARY, fragment)
    fragment = _TAG_RE.sub("", fragment)
    text = html_lib.unescape(fragment)
    text = text.replace(" ", " ").replace("—", " - ").replace("§", "Section ")

    lines: list[str] = []
    for raw in text.split(_BOUNDARY):
        # Whitespace inside a piece includes the newlines the UCC template
        # pretty-prints into the middle of sentences, so it all collapses.
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            continue
        # `<span class="num">(1)</span>` lands on its own line, one line above
        # the `<div class="content">` it labels. Rejoining them is what keeps
        # "(1)" attached to the rule it numbers.
        if lines and _BARE_ENUMERATOR_RE.match(lines[-1]):
            lines[-1] = f"{lines[-1]} {line}"
            continue
        lines.append(line)

    # A trailing bare enumerator has nothing to label; drop it rather than emit
    # a paragraph that is just "(16)".
    if lines and _BARE_ENUMERATOR_RE.match(lines[-1]):
        lines.pop()
    return "\n\n".join(lines)


def parse_lii_page(page_html: str, url: str) -> Statute | None:
    """Extract one statutory section from an LII page."""
    body = ""
    for strategy in _BODY_STRATEGIES:
        match = strategy.search(page_html)
        if not match:
            continue
        body = _strip_html(match.group(0))
        if body.strip():
            break
    if not body.strip():
        return None

    heading_match = _H1_RE.search(page_html)
    heading = (
        re.sub(r"\s+", " ", html_lib.unescape(_TAG_RE.sub("", heading_match.group(1)))).strip()
        if heading_match
        else ""
    )
    heading = heading.replace("§", "Section")

    split = _H1_SPLIT_RE.match(heading)
    citation = (split.group("citation") if split else heading).strip()
    title = (split.group("title") if split else "").strip()

    return Statute(citation=citation, title=title, body=body, url=url)


def statutes_to_markdown(
    *,
    document_title: str,
    statutes: list[Statute],
    collection_url: str,
    note: str,
    max_words: int = 1300,
) -> str:
    """Assemble several statutory sections into one markdown document.

    Sections are grouped rather than written one file per statute for a
    retrieval reason: a single provision is 150 words, which produces one chunk
    with no neighbours, and a corpus of forty such files would make document-level
    recall trivially high for the wrong reason. Grouping the provisions of one Act
    into one document makes the legal_reference tier structurally comparable to a
    drug label - one document, several named sections.
    """
    header = [
        f"# {document_title}",
        "",
        f"> Source: {collection_url}",
        "> Public-domain U.S. statutory text, retrieved from the Cornell Legal",
        "> Information Institute (law.cornell.edu) and cleaned from HTML.",
        f"> {note}",
        "> Reference material for a retrieval demo. This is not legal advice.",
        "",
    ]

    # Provisions vary enormously in length - 9 U.S.C. 2 is 60 words, 15 U.S.C.
    # 45 is over 3,000 - so the budget is shared evenly rather than consumed
    # first-come. Without the per-section share, one long provision produces a
    # document three times the size of every other document in the corpus, and
    # document-length differences start showing up in retrieval scores.
    share = max(max_words // max(len(statutes), 1), 120)

    body: list[str] = []
    used = 0
    for statute in statutes:
        if body and used >= max_words:
            break
        text, trimmed = _trim_paragraphs(statute.body, share)
        body.append(f"## {statute.heading}")
        body.append("")
        body.append(text)
        if trimmed:
            body.append("")
            body.append(
                f"> Excerpt: the opening subsections of {statute.citation}. "
                f"Full text at {statute.url}"
            )
        body.append("")
        used += len(text.split())

    return "\n".join(header + body).strip() + "\n"


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _trim_paragraphs(text: str, max_words: int) -> tuple[str, bool]:
    """Cut text to a word budget, at a paragraph boundary where possible.

    Paragraph boundaries are preferred, but they are not always available: a
    statutory subsection or a contract clause is routinely one 900-word block
    with no blank line in it. A rule that only cuts between paragraphs cannot
    trim such a block at all, so the budget silently stops applying to exactly
    the sections that most need it. When one paragraph is over budget on its
    own, the cut therefore falls back to a SENTENCE boundary inside it.
    """
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    kept: list[str] = []
    used = 0
    truncated = False

    for paragraph in paragraphs:
        words = len(paragraph.split())
        remaining = max_words - used

        if words <= remaining:
            kept.append(paragraph)
            used += words
            continue

        if kept:
            # There is already content; stop cleanly at this paragraph break.
            return "\n\n".join(kept), True

        # First paragraph and already over budget: cut inside it.
        sentences = _SENTENCE_SPLIT_RE.split(paragraph)
        head: list[str] = []
        length = 0
        for sentence in sentences:
            sentence_words = len(sentence.split())
            if head and length + sentence_words > max_words:
                break
            head.append(sentence)
            length += sentence_words
        kept.append(" ".join(head).strip())
        used += length
        truncated = True

    return "\n\n".join(kept), truncated


# ==========================================================================
# Part B: CUAD contract clauses
# ==========================================================================

# EDGAR page furniture: "Page -3-", "- 12 -", "<PAGE>", form feeds.
_PAGE_ARTEFACT_RE = re.compile(
    r"^\s*(?:<PAGE>|\f|Page\s*-?\s*\d+\s*-?|-\s*\d+\s*-|\[?\d{1,3}\]?)\s*$",
    re.IGNORECASE,
)
_SENTENCE_END_RE = re.compile(r"""[.!?:;"')\]]\s*$""")
# "12. GOVERNING LAW." / "12.3 Governing Law." / "2.4. Prices."
_CLAUSE_LABEL_RE = re.compile(
    r"^\s*(?P<num>\d{1,2}(?:\.\d{1,2})?)\.?\s+"
    r"(?P<name>[A-Z][A-Za-z' /-]{2,60}?)\s*[.:]\s*(?P<rest>.*)$"
)
# "12. GOVERNING LAW" as a standalone all-caps heading line, no trailing period.
_CAPS_HEADING_RE = re.compile(
    r"^\s*(?P<num>\d{1,2}(?:\.\d{1,2})?)\.?\s+(?P<name>[A-Z][A-Z' /-]{3,60})\s*$"
)


@dataclass
class Clause:
    """One numbered contract clause."""

    number: str
    name: str
    body: str

    @property
    def word_count(self) -> int:
        return len(self.body.split())


def clean_contract_text(raw: str) -> list[str]:
    """Reflow fixed-width EDGAR contract text into paragraphs.

    The rule that does the work: a line joins the paragraph before it unless
    that paragraph already ended at a sentence boundary. Blank lines are NOT
    trusted as paragraph breaks, because a page break in a print-formatted
    filing inserts several of them in the middle of a sentence - which is why
    the naive "split on blank lines" reflow produces paragraphs that start
    mid-clause.

    A recognised clause label always starts a new paragraph regardless, since
    that is a real structural boundary rather than a wrapping artefact.
    """
    paragraphs: list[str] = []

    for raw_line in raw.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line or _PAGE_ARTEFACT_RE.match(line):
            continue

        starts_clause = bool(_CLAUSE_LABEL_RE.match(line) or _CAPS_HEADING_RE.match(line))
        # A bare all-caps heading ("12. GOVERNING LAW") is COMPLETE even though
        # it does not end in punctuation - that is what a heading looks like.
        # Without this the continuation rule swallows the clause body into the
        # heading line, and the clause after it silently inherits the previous
        # clause's text: exactly the cross-section bleed this module exists to
        # prevent, arrived at from the other direction.
        previous_is_heading = bool(paragraphs) and bool(
            _CAPS_HEADING_RE.match(paragraphs[-1])
        )
        if (
            paragraphs
            and not starts_clause
            and not previous_is_heading
            and not _SENTENCE_END_RE.search(paragraphs[-1])
        ):
            paragraphs[-1] = f"{paragraphs[-1]} {line}"
            continue
        paragraphs.append(line)

    return paragraphs


def extract_clauses(paragraphs: list[str]) -> list[Clause]:
    """Group reflowed paragraphs into numbered clauses.

    Text before the first recognised label belongs to no clause and is dropped:
    in a filing that is the caption, the recitals and the signature block.
    """
    clauses: list[Clause] = []

    for paragraph in paragraphs:
        caps = _CAPS_HEADING_RE.match(paragraph)
        labelled = _CLAUSE_LABEL_RE.match(paragraph)

        if caps:
            clauses.append(
                Clause(number=caps.group("num"), name=caps.group("name").title(), body="")
            )
            continue
        if labelled:
            name = labelled.group("name")
            clauses.append(
                Clause(
                    number=labelled.group("num"),
                    name=name.title() if name.isupper() else name,
                    body=labelled.group("rest").strip(),
                )
            )
            continue
        if clauses:
            clauses[-1].body = f"{clauses[-1].body}\n\n{paragraph}".strip()

    return [c for c in clauses if c.body.strip()]


def clauses_to_markdown(
    *,
    document_title: str,
    source_name: str,
    clauses: list[Clause],
    source_url: str,
    max_words: int = 1100,
) -> str:
    """Assemble selected contract clauses into one markdown document."""
    header = [
        f"# {document_title}",
        "",
        f"> Source: {source_url}",
        "> Sample clauses from a real commercial contract filed with the U.S.",
        "> SEC, via the CUAD corpus (Atticus Project, CC BY 4.0).",
        f"> Contract: {source_name}",
        "> Reference material for a retrieval demo. This is not legal advice.",
        "",
    ]

    # Same per-section share as the statutes, and for the same reason: clause
    # extraction from fixed-width text occasionally mis-detects a boundary and
    # produces one clause that swallowed the rest of the filing. Sharing the
    # budget bounds the damage to that one clause instead of letting it become
    # a 5,000-word document.
    share = max(max_words // max(len(clauses), 1), 100)

    body: list[str] = []
    used = 0
    for clause in clauses:
        if body and used >= max_words:
            break
        text, trimmed = _trim_paragraphs(clause.body, share)
        body.append(f"## {clause.number}. {clause.name}")
        body.append("")
        body.append(text)
        if trimmed:
            body.append("")
            body.append("> Excerpt: the opening of this clause.")
        body.append("")
        used += len(text.split())

    return "\n".join(header + body).strip() + "\n"
