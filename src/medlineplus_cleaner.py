"""
MedlinePlus health topics (NLM web service) -> clean markdown.

MedlinePlus is the patient-facing counterpart to the PDQ health-professional
summaries, written by the National Library of Medicine at a general-reader
reading level. It fills a real gap in the scaled corpus: the PDQ patient
summaries cover cancer TYPES, and MedlinePlus covers the surrounding topics a
patient actually asks about - chemotherapy, radiation, palliative care,
cancer screening, living with cancer, cancer in children - under its own
question-shaped headings.

TWO THINGS ABOUT THE SOURCE FORMAT
----------------------------------
1. THE SUMMARY ARRIVES AS HTML INSIDE XML, WITH SEARCH HIGHLIGHTING. The web
   service wraps every word that matched the query in <span class="qt0">
   markers. Those are an artefact of the query, not of the document: fetch the
   same topic with a different search term and the markup moves. They are
   stripped, and the text underneath is identical either way.

2. HEADINGS ARE THE TEXT BETWEEN PARAGRAPHS, NOT HEADING TAGS. The summary is
   a flat run of "What is breast cancer?<p>...</p><p>...</p>What causes
   it?<p>...". So a segment that sits OUTSIDE a <p> and ends in a question mark
   or colon is the heading for the paragraphs that follow it. Reconstructing
   that is what gives these documents real sections to chunk on instead of one
   900-word block, and the question-shaped headings are unusually good
   retrieval targets because users ask questions in the same shape.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

_TAG_RE = re.compile(r"<[^>]+>")
_PARA_RE = re.compile(r"<p\b[^>]*>(?P<p>.*?)</p>", re.IGNORECASE | re.DOTALL)
# List items are marked in a PRE-PASS rather than matched as a block, because
# MedlinePlus nests lists ("Treatments include: <ul><li>Surgery such as
# <ul><li>A mastectomy...") and a non-greedy <ul>...</ul> match ends at the
# INNER </ul>. That left the remainder of the outer list sitting between two
# blocks, where the heading rule promoted 40 words of treatment options into a
# section heading. Marking the items first makes nesting irrelevant.
_LIST_ITEM_MARK = "\x00LI\x00"
_LI_OPEN_RE = re.compile(r"<li\b[^>]*>", re.IGNORECASE)
_LIST_TAG_RE = re.compile(r"</?(?:ul|ol|li)\b[^>]*>", re.IGNORECASE)
_LIST_CLOSE_RE = re.compile(r"</(?:ul|ol)\s*>", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
# Stripping tags leaves a space where the tag was, so "cancer<span>?</span>"
# becomes "cancer ?". Cosmetic in isolation, but these strings are the section
# HEADINGS, and a heading is what a citation shows the reader.
# A period is stray punctuation only when no digit follows it. Without
# the lookahead this turns the statistic "P = .03" into "P =.03" - a
# form no journal prints, and one token where there were two.
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,;:?!%\)\]]|\.(?!\d))")
_SPACE_AFTER_OPEN_RE = re.compile(r"([\(\[])\s+")
# A trailing "Learn More"/"Start Here" block and the NIH boilerplate are
# navigation, not content.
_DROP_HEADING_RE = re.compile(
    r"^(learn more|start here|related issues|see also|clinical trials|"
    r"journal articles|reference desk|find an expert|patient handouts|"
    r"videos and tutorials|statistics and research|no links available)",
    re.IGNORECASE,
)


class MedlinePlusParseError(ValueError):
    """The topic is unusable. Caller logs and skips."""


@dataclass
class HealthTopic:
    """One cleaned MedlinePlus health topic."""

    url: str
    title: str
    alt_titles: tuple[str, ...]
    mesh_terms: tuple[str, ...]
    groups: tuple[str, ...]
    sections: list[tuple[str, str]] = field(default_factory=list)

    def word_count(self) -> int:
        return sum(len(body.split()) for _, body in self.sections)


def strip_markup(text: str) -> str:
    """Remove tags and search-highlight spans, unescape entities."""
    plain = _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", text)))
    plain = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", plain)
    plain = _SPACE_AFTER_OPEN_RE.sub(r"\1", plain)
    return plain.strip()


def parse_summary(summary_html: str) -> list[tuple[str, str]]:
    """Rebuild (heading, body) sections from the flat summary HTML.

    Blocks (<p>, <ul>, <ol>) are body. Text BETWEEN blocks is a heading for the
    blocks that follow it. Text before the first heading goes under "Overview",
    so nothing is dropped for want of a heading.
    """
    sections: list[tuple[str, str]] = []
    current_heading = "Overview"
    current_body: list[str] = []

    def flush() -> None:
        body = "\n\n".join(b for b in current_body if b).strip()
        if body and not _DROP_HEADING_RE.match(current_heading):
            sections.append((current_heading, body))
        current_body.clear()

    def add_plain(text: str) -> None:
        """A run of markup-free text between blocks: heading or body."""
        nonlocal current_heading
        between = strip_markup(text)
        if not between:
            return
        # A run between blocks is a heading when it reads like one. A long run
        # that reads like prose is kept as body instead, so a stray un-tagged
        # sentence is never promoted into a heading.
        if between.endswith(("?", ":")) or len(between.split()) <= 12:
            flush()
            current_heading = between.rstrip(":").strip()
        else:
            current_body.append(between)

    def add_between(raw: str) -> None:
        """Handle a run of markup that sits between two <p> blocks.

        The run can be a heading, a list, or BOTH - MedlinePlus ends a section
        with a list and then writes the next question immediately after the
        closing </ul>, with no paragraph in between. So the run is split at the
        LAST list close: everything up to it is the list (nesting included),
        and the tail after it is a fresh plain run. Without that split the next
        section's heading becomes the last bullet of the previous list, which
        silently merges two sections.
        """
        last_close = None
        for close in _LIST_CLOSE_RE.finditer(raw):
            last_close = close
        if last_close is None:
            add_plain(raw)
            return

        list_part, tail = raw[:last_close.start()], raw[last_close.end():]
        marked = _LIST_TAG_RE.sub(" ", _LI_OPEN_RE.sub(_LIST_ITEM_MARK, list_part))
        lead, _, rest = marked.partition(_LIST_ITEM_MARK)
        add_plain(lead)
        items = [strip_markup(i) for i in rest.split(_LIST_ITEM_MARK)]
        bullets = "\n".join(f"- {item}" for item in items if item)
        if bullets:
            current_body.append(bullets)
        add_between(tail)

    position = 0
    for match in _PARA_RE.finditer(summary_html):
        add_between(summary_html[position:match.start()])
        position = match.end()
        paragraph = strip_markup(_LIST_TAG_RE.sub(" ", match.group("p")))
        if paragraph:
            current_body.append(paragraph)

    add_between(summary_html[position:])
    flush()
    return sections


def parse_topic(
    url: str,
    title: str,
    summary_html: str,
    alt_titles: tuple[str, ...] = (),
    mesh_terms: tuple[str, ...] = (),
    groups: tuple[str, ...] = (),
) -> HealthTopic:
    """Build a HealthTopic from one web-service document element."""
    clean_title = strip_markup(title)
    if not clean_title:
        raise MedlinePlusParseError(f"{url}: no title")
    sections = parse_summary(summary_html)
    if not sections:
        raise MedlinePlusParseError(f"{url}: no summary sections")
    return HealthTopic(
        url=url,
        title=clean_title,
        alt_titles=tuple(dict.fromkeys(strip_markup(a) for a in alt_titles if a)),
        mesh_terms=tuple(dict.fromkeys(strip_markup(m) for m in mesh_terms if m)),
        groups=tuple(dict.fromkeys(strip_markup(g) for g in groups if g)),
        sections=sections,
    )


def to_markdown_document(topic: HealthTopic, max_words: int = 2200) -> str:
    """Render one health topic as a corpus document."""
    from .corpus_fetch import provenance_header, truncate_words

    header_lines = [
        "MedlinePlus health topic, U.S. National Library of Medicine. "
        "Public domain (U.S. Government work).",
        "Patient-facing general-reader text.",
    ]
    if topic.alt_titles:
        header_lines.append(f"Also listed as: {', '.join(topic.alt_titles[:6])}")
    if topic.mesh_terms:
        header_lines.append(f"MeSH terms: {', '.join(topic.mesh_terms[:8])}")
    header_lines.append(
        "Curated excerpt: topic summary only. Navigation, external link lists "
        "and related-topic sections removed. Not medical advice."
    )

    blocks = [f"## {heading}\n\n{body}" for heading, body in topic.sections]
    body_text, truncated = truncate_words("\n\n".join(blocks), max_words)
    if truncated:
        header_lines.append(f"Trimmed to ~{max_words} words.")

    markdown = provenance_header(topic.title, topic.url, header_lines) + "\n" + body_text
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).rstrip() + "\n"
    # The `NIH: National Cancer Institute` attribution line MedlinePlus appends.
    from .corpus_repair import repair_markdown

    return repair_markdown(markdown)
