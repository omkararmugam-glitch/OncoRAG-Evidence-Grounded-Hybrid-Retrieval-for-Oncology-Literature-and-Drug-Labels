"""
Turn a raw U.S. judicial opinion into sectioned markdown.

THE PROBLEM THIS SOLVES
-----------------------
The medical tiers arrive pre-structured: a drug label already has a
"Contraindications" heading, so `chunking.py` gets a section boundary for free.
Judicial opinions do not. What arrives is a wall of prose broken, at best, by a
bare roman numeral on its own line:

    Justice Breyer delivered the opinion of the Court.
    This case focuses upon an arbitration rule ... We must decide whether a
    court or an NASD arbitrator should apply the rule. We conclude that the
    matter is for the arbitrator.
    I
    The underlying controversy arises out of investment advice that Dean
    Witter Reynolds, Inc. provided its client ...

Windowed by size, that produces chunks that begin mid-facts and end mid-holding
- the legal equivalent of merging Contraindications with Adverse Reactions.

WHAT THIS MODULE DOES, AND WHAT IT REFUSES TO DO
------------------------------------------------
It assigns each PARAGRAPH one of the five conventional roles - Facts, Issue,
Holding, Analysis, Disposition - and emits consecutive same-role paragraphs
under one markdown heading. Two rules keep this honest:

  * ROLES ARE ASSIGNED FROM EXPLICIT CUES, NOT FROM POSITION ALONE. "We granted
    certiorari to decide whether", "We hold that", "It is so ordered" are
    formulaic in U.S. appellate writing and are what the classifier keys on. A
    paragraph with no cue inherits the role already in force, which defaults to
    Analysis. There is no attempt to guess a role from topic modelling, because
    a wrong section heading is worse than a generic one.

  * NO TEXT IS MOVED, DUPLICATED OR DROPPED. Sections are cuts through the
    paragraph stream in its original order. The alternative - hoisting the
    holding sentence out of the middle of a paragraph into its own "Holding"
    section - would either duplicate it or leave a hole in the reasoning, and
    both corrupt a corpus that exists to be quoted accurately.

The roman-numeral part markers the opinion supplies ARE used, as hard section
boundaries, because those are real structure the author wrote rather than
structure this module inferred.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Role vocabulary. Order is the conventional reading order of an opinion and is
# used only for display; classification itself is cue-driven, not positional.
# --------------------------------------------------------------------------
ROLE_HEADINGS: dict[str, str] = {
    "facts": "Facts and Procedural History",
    "issue": "Issue Presented",
    "holding": "Holding",
    "analysis": "Analysis",
    "disposition": "Disposition",
}

# Cues are matched case-insensitively against the paragraph text. Each list is
# deliberately made of FORMULAE rather than keywords: "question presented" is a
# term of art that appears where the issue is stated, whereas the word
# "question" appears everywhere.
_ISSUE_CUES = re.compile(
    r"\b("
    r"question(?:s)? presented"
    r"|we granted (?:a writ of )?certiorari to (?:decide|determine|consider|resolve)"
    r"|we granted certiorari(?:[^.]{0,80})?to (?:decide|determine|consider|resolve)"
    r"|we must decide whether"
    r"|the (?:sole )?question (?:before us |in this case )?is whether"
    r"|the (?:issue|question) (?:before us|presented|we (?:must )?(?:decide|resolve))"
    r"|we (?:consider|address) whether"
    r"|this case (?:presents the question|requires us to decide)"
    r")\b",
    re.IGNORECASE,
)
_HOLDING_CUES = re.compile(
    r"\b("
    r"we (?:now |therefore |thus |accordingly )?hold"
    r"|we (?:therefore |thus |accordingly )?conclude that"
    r"|we hold today"
    r"|held:"
    r")\b",
    re.IGNORECASE,
)
_DISPOSITION_CUES = re.compile(
    r"("
    r"\bit is so ordered\b"
    r"|\bthe judgment[^.]{0,120}\bis (?:hereby )?(?:affirmed|reversed|vacated)"
    r"|\bwe (?:therefore |accordingly |thus )?(?:affirm|reverse|vacate)\b"
    r"|\bis (?:affirmed|reversed|vacated) and (?:the case is )?remanded\b"
    r"|\bremanded for (?:further )?proceedings consistent with this opinion\b"
    r")",
    re.IGNORECASE,
)
# Facts cues fire only while the opinion is still in its opening movement; see
# `_assign_roles`. They describe what happened below, in the past tense.
_FACTS_CUES = re.compile(
    r"("
    # A paragraph that OPENS by naming a party is reciting what that party did.
    r"^(?:petitioner|respondent|plaintiff|defendant|appellant|appellee)s?\b"
    r"|\bthe (?:district|trial) court\b"
    r"|\bthe court of appeals\b"
    r"|\bfiled (?:suit|a complaint|this (?:action|lawsuit))\b"
    r"|\bbrought (?:suit|this action)\b"
    r"|\b(?:petitioner|respondent|plaintiff|defendant)s?\s+"
    r"(?:is|was|are|were|sued|filed|purchased|signed|hired|defaulted|entered)\b"
    r"|\bentered into (?:a|an|the)\b"
    r"|\bthe underlying (?:controversy|dispute)\b"
    r"|\bthis (?:case|dispute) (?:arises|arose) (?:out of|from)\b"
    r")",
    re.IGNORECASE,
)

# A line that is nothing but a part marker: "I", "II.", "III", "A", "B".
_PART_MARKER_RE = re.compile(r"^\s*(?P<marker>[IVXLC]{1,5}|[A-D])\s*\.?\s*$")
# "Justice Breyer delivered the opinion of the Court." and its variants.
_BYLINE_RE = re.compile(
    r"^\s*(?:mr\.?\s+)?(?:chief\s+)?justice\s+[A-Za-z'\-. ]+?"
    r"(?:,\s*with whom[^.]*,)?\s*(?:delivered|announced|filed)\b[^.]*\.",
    re.IGNORECASE,
)
# Star-pagination and reporter artefacts CAP leaves in the text.
_PAGE_MARKER_RE = re.compile(r"\*\d+")
_FOOTNOTE_MARKER_RE = re.compile(r"(?<=[a-z.,;:)])\s*\[\d{1,3}\]")


@dataclass
class OpinionSection:
    """One role-labelled run of paragraphs."""

    role: str
    heading: str
    paragraphs: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(self.paragraphs).strip()

    @property
    def word_count(self) -> int:
        return len(self.text.split())


# --------------------------------------------------------------------------
# Cleaning
# --------------------------------------------------------------------------
def normalize_text(raw: str) -> str:
    """Repair the typographic damage bulk case-law text arrives with.

    Bulk sources are OCR'd or converted from print reporters, so they carry
    curly quotes, en/em dashes, ligatures and stray star-pagination markers.
    Left in place these hurt BM25 specifically: `tokenize()` splits on
    non-alphanumerics, so a smart-quoted term and a straight-quoted one become
    different tokens, and a query typed with an ordinary apostrophe misses.
    """
    text = unicodedata.normalize("NFKC", raw)
    replacements = {
        "“": '"', "”": '"', "‘": "'", "’": "'",
        "–": "-", "—": " - ", "…": "...", "§": "Section ",
        "�": "'",   # the replacement char CAP leaves where a quote was
    }
    for bad, good in replacements.items():
        text = text.replace(bad, good)

    text = _PAGE_MARKER_RE.sub("", text)
    text = _FOOTNOTE_MARKER_RE.sub("", text)
    # Reporter ellipses like ". . ." collapse to a single token.
    text = re.sub(r"\.\s+\.\s+\.", "...", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_SENTENCE_END_RE = re.compile(r"""[.!?:;"')\]]\s*$""")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _paragraphs(text: str) -> list[tuple[str, str | None]]:
    """Split into (paragraph, part_marker) pairs.

    Bulk case-law text puts ONE PARAGRAPH PER LINE rather than separating
    paragraphs with a blank line - it is converted from a print reporter, not
    authored as markdown. Splitting on blank lines therefore yields a single
    paragraph for the entire opinion, which collapses every section boundary
    this module exists to find. So each non-empty line is a paragraph.

    Two exceptions keep that from over-splitting:

      * A line that does not end at a sentence boundary is a wrapped
        continuation, and is joined to the one before it. That is what puts
        "Justice Breyer" back together with "delivered the opinion of the
        Court.", and "the judgment ... is" back together with "Reversed."

      * A line that is nothing but a part marker ("I", "II.", "A") is a
        boundary, not a paragraph. It is carried onto the next real paragraph
        and dropped from the stream.
    """
    out: list[tuple[str, str | None]] = []
    pending_marker: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        marker_match = _PART_MARKER_RE.match(line)
        if marker_match:
            pending_marker = marker_match.group("marker")
            continue

        if out and not _SENTENCE_END_RE.search(out[-1][0]):
            out[-1] = (f"{out[-1][0]} {line}", out[-1][1])
            continue

        out.append((line, pending_marker))
        pending_marker = None

    return out


def _split_intro_at_holding(paragraph: str) -> tuple[str, str] | None:
    """Cut a curtain-raiser paragraph into (issue part, holding part).

    The standard U.S. appellate opening states the question and then answers it
    in the same breath:

        "... We must decide whether a court or an NASD arbitrator should apply
        the rule to the underlying controversy. We conclude that the matter is
        for the arbitrator."

    Those two sentences are the Issue and the Holding, and leaving them fused
    means the corpus has no Holding section at all for most opinions. The cut is
    made at a SENTENCE boundary, in place, so nothing is reordered, duplicated
    or lost - the only thing that changes is where the heading goes.

    Returns None when the paragraph does not have both cues in that order, or
    when the holding sentence is not a clean tail.
    """
    issue = _ISSUE_CUES.search(paragraph)
    holding = _HOLDING_CUES.search(paragraph)
    if not issue or not holding or holding.start() <= issue.start():
        return None

    sentences = _SENTENCE_SPLIT_RE.split(paragraph)
    offset = 0
    for index, sentence in enumerate(sentences):
        end = offset + len(sentence)
        if offset <= holding.start() < end:
            head = " ".join(sentences[:index]).strip()
            tail = " ".join(sentences[index:]).strip()
            return (head, tail) if head and tail else None
        offset = end + 1
    return None


# How many paragraphs a disposition may span. It is a sentence or two - "the
# judgment is reversed and the case is remanded" then "It is so ordered." -
# never a section of argument.
_MAX_DISPOSITION_PARAGRAPHS = 3


def _disposition_span(
    paragraphs: list[tuple[str, str | None]]
) -> tuple[int, int] | None:
    """(start, end_exclusive) of the disposition, or None.

    "It is so ordered." is the hard end of a U.S. Supreme Court opinion, and it
    appears exactly once. Everything after it - and in bulk case-law text there
    is usually a great deal after it - is reporter apparatus: footnotes,
    concurrences, dissents. That matters more than it sounds. On the first build
    of this tier, Jerman v. Carlisle came out as a 4,249-word document whose
    "Disposition" was 30 paragraphs long, because 28 paragraphs of footnotes had
    been swept in behind the real two-sentence disposition. The end marker is
    what cuts them off.

    Without that marker the disposition is found by position instead: a cue in
    the closing quarter of the opinion. "Reversed" and "affirmed" are also what
    the court BELOW did, recited in the facts, so an early cue is not believed.
    """
    total = len(paragraphs)
    if not total:
        return None

    end_marker = next(
        (i for i, (p, _m) in enumerate(paragraphs) if "so ordered" in p.lower()),
        None,
    )
    if end_marker is not None:
        start = end_marker
        floor = max(0, end_marker - _MAX_DISPOSITION_PARAGRAPHS + 1)
        while start > floor and _DISPOSITION_CUES.search(paragraphs[start - 1][0]):
            start -= 1
        return start, end_marker + 1

    closing_starts = max(1, int(total * 0.75))
    for index, (paragraph, _marker) in enumerate(paragraphs):
        if index < closing_starts or not _DISPOSITION_CUES.search(paragraph):
            continue
        return index, min(index + _MAX_DISPOSITION_PARAGRAPHS, total)
    return None


def _assign_roles(paragraphs: list[tuple[str, str | None]]) -> list[tuple[str, str]]:
    """Give every paragraph a role.

    Structure the author actually wrote is preferred over structure this module
    infers, so the opinion's own part markers drive the segmentation and cue
    matching only names the resulting blocks:

      1. The DISPOSITION is split off first, from the end (see
         `_disposition_start`). It is terminal: nothing after it is analysis.
      2. The INTRO - everything before the first part marker - is where U.S.
         appellate opinions state the question and answer it, so it is
         classified by cue and split at the holding sentence when it carries
         both.
      3. THE FIRST MARKED PART is the factual recitation when it reads like one
         (a facts cue in its opening paragraph). This is the single positional
         assumption in the module, and it is the reliable one: "Part I" is the
         statement of the case in the overwhelming majority of opinions.
      4. EVERY LATER PART is analysis. Courts state sub-holdings throughout
         their reasoning, so latching onto a mid-opinion "we hold" would put
         the rest of the argument under a Holding heading - the sub-holding is
         better left inside the analysis that earns it.

    When an opinion carries no part markers at all, rule 3 degrades to "the
    paragraphs that keep matching facts cues", and rule 4 to everything after.
    """
    assigned: list[tuple[str, str]] = []
    span = _disposition_span(paragraphs)
    if span is None:
        body, tail = paragraphs, []
    else:
        start, end = span
        body, tail = paragraphs[:start], paragraphs[start:end]
        # Paragraphs beyond `end` are footnotes and separate opinions. They are
        # dropped, not appended: a footnote indexed as a chunk is a citation
        # string with no claim in it, and a dissent indexed as a chunk states
        # law that did not prevail.

    has_markers = any(marker for _text, marker in body)
    in_intro = True
    part_index = 0
    running = "facts"

    for index, (paragraph, marker) in enumerate(body):
        if marker:
            in_intro = False
            part_index += 1
            # First marked part: facts if it opens like one, else straight to
            # analysis. Later parts are always analysis.
            if part_index == 1 and _FACTS_CUES.search(paragraph):
                running = "facts"
            else:
                running = "analysis"

        if in_intro:
            split = _split_intro_at_holding(paragraph)
            if split:
                assigned.append((split[0], "issue"))
                assigned.append((split[1], "holding"))
                continue
            if _ISSUE_CUES.search(paragraph):
                assigned.append((paragraph, "issue"))
                continue
            if _HOLDING_CUES.search(paragraph):
                assigned.append((paragraph, "holding"))
                continue
            if has_markers:
                # An unmarked opening paragraph with no cue is scene-setting.
                assigned.append((paragraph, "facts"))
                continue
            # No part markers anywhere: fall back to following the facts cues.
            if index == 0 or (running == "facts" and _FACTS_CUES.search(paragraph)):
                running = "facts"
                assigned.append((paragraph, "facts"))
                continue
            running = "analysis"

        assigned.append((paragraph, running))

    assigned.extend((paragraph, "disposition") for paragraph, _marker in tail)
    return assigned


def build_sections(text: str) -> list[OpinionSection]:
    """Clean, split and role-label an opinion body into sections."""
    paragraphs = _paragraphs(normalize_text(text))

    # The authorship line ("Justice Breyer delivered the opinion of the Court.")
    # is reporter apparatus, not opinion text. It is dropped only when it is the
    # WHOLE of the leading paragraph - some opinions run straight from the
    # byline into the first sentence, and truncating those would lose content.
    if paragraphs and not _BYLINE_RE.sub("", paragraphs[0][0]).strip():
        paragraphs = paragraphs[1:]

    if not paragraphs:
        return []

    sections: list[OpinionSection] = []
    seen_roles: dict[str, int] = {}

    for paragraph, role in _assign_roles(paragraphs):
        if sections and sections[-1].role == role:
            sections[-1].paragraphs.append(paragraph)
            continue
        seen_roles[role] = seen_roles.get(role, 0) + 1
        heading = ROLE_HEADINGS[role]
        # A role can legitimately recur - a court often states a sub-holding,
        # analyses it, then states the next one. Numbering the repeats keeps
        # every heading unique, which the chunker needs, without pretending the
        # second one is a different kind of section.
        if seen_roles[role] > 1:
            heading = f"{heading} ({seen_roles[role]})"
        sections.append(OpinionSection(role=role, heading=heading, paragraphs=[paragraph]))

    return sections


def _allocate(demands: list[int], budget: int) -> list[int]:
    """Water-fill `budget` across `demands`, giving no one more than it wants.

    Everyone starts with an equal share. Anyone whose demand is below its share
    takes only what it needs and returns the surplus to the pool, which is then
    re-divided among those still short. Repeats until no surplus moves.
    """
    remaining = list(demands)
    allocation = [0] * len(demands)
    pool = budget

    while pool > 0:
        open_indexes = [i for i, want in enumerate(remaining) if want > 0]
        if not open_indexes:
            break
        share = pool // len(open_indexes)
        if share == 0:
            # Fewer words left than claimants: hand them out one at a time.
            for i in open_indexes[:pool]:
                allocation[i] += 1
                remaining[i] -= 1
            break
        moved = 0
        for i in open_indexes:
            take = min(share, remaining[i])
            allocation[i] += take
            remaining[i] -= take
            moved += take
        if moved == 0:
            break
        pool -= moved

    return allocation


def trim_to_budget(
    sections: list[OpinionSection], max_words: int
) -> tuple[list[OpinionSection], bool]:
    """Cut the opinion to a word budget WITHOUT losing a section.

    A full SCOTUS opinion runs 5,000-15,000 words. Indexed whole, two of them
    would outweigh the entire medical corpus and every cross-domain measurement
    would become a measurement of corpus size instead of retrieval quality. So
    there has to be a budget, and at ~1300 words it sits in line with the other
    four tiers (718-1091 words per document).

    THE OBVIOUS RULE IS THE WRONG ONE. Filling the budget section by section and
    stopping when it runs out drops whichever sections come last - and in an
    opinion those are the Analysis and the Disposition, the reasoning and the
    result. Measured on the first build of this tier, that rule produced 20
    documents containing 13 Facts sections and 2 Analysis sections: a case-law
    corpus that had thrown away the law.

    So the budget is WATER-FILLED across sections instead. Every section gets an
    equal share; short sections take only what they need and hand the surplus
    back to the long ones. Each section is then cut to its allocation at a
    PARAGRAPH boundary, keeping at least its opening paragraph. The result is
    that all five canonical sections survive in every document, and what gets
    dropped is the tail of the longest argument - which is the right thing to
    lose, because a chunk of mid-argument is the part least likely to stand on
    its own out of context anyway.

    The Disposition is exempt and always kept whole: it is two sentences, and a
    case record that does not say who won is not a usable legal document.
    """
    if not sections:
        return sections, False

    disposition = [s for s in sections if s.role == "disposition"]
    body = [s for s in sections if s.role != "disposition"]
    if not body:
        return sections, False

    reserved = sum(s.word_count for s in disposition)
    budget = max(max_words - reserved, len(body))
    allocation = _allocate([s.word_count for s in body], budget)

    kept: list[OpinionSection] = []
    truncated = False
    for section, allowed in zip(body, allocation):
        if section.word_count <= allowed:
            kept.append(section)
            continue

        paragraphs: list[str] = []
        used = 0
        for paragraph in section.paragraphs:
            words = len(paragraph.split())
            if paragraphs and used + words > allowed:
                break
            paragraphs.append(paragraph)
            used += words
        kept.append(
            OpinionSection(role=section.role, heading=section.heading, paragraphs=paragraphs)
        )
        truncated = True

    return kept + disposition, truncated


# --------------------------------------------------------------------------
# Markdown emission
# --------------------------------------------------------------------------
def to_markdown_document(
    *,
    title: str,
    court: str,
    decision_date: str,
    citation: str,
    docket_number: str,
    opinion_text: str,
    source_url: str,
    text_provenance: str,
    selected_by: str,
    topic: str,
    max_words: int = 1400,
) -> str:
    """Assemble the final markdown file for one opinion.

    The header block mirrors the Wikipedia tier's: an H1 title, then a quoted
    provenance stanza that `ingestion.py` already knows how to read the
    `> Source:` line out of. Nothing tier-specific is needed downstream.
    """
    sections, truncated = trim_to_budget(build_sections(opinion_text), max_words)

    header = [
        f"# {title}",
        "",
        f"> Source: {source_url}",
        f"> Real U.S. court opinion, public domain. {text_provenance}",
        f"> Selected by: {selected_by}",
        f"> Court: {court}",
        f"> Decided: {decision_date}",
    ]
    if citation:
        header.append(f"> Citation: {citation}")
    if docket_number:
        header.append(f"> Docket: {docket_number}")
    if topic:
        header.append(f"> Corpus topic: {topic}")
    if truncated:
        header.append(
            f"> Curated excerpt: trimmed to ~{max_words} words. The budget is "
            "shared across sections at paragraph boundaries, so every section "
            "of the opinion is represented rather than the tail being dropped."
        )
    header.append(
        "> Reference material for a retrieval demo. This is not legal advice."
    )
    header.append("")

    body: list[str] = []
    for section in sections:
        body.append(f"## {section.heading}")
        body.append("")
        body.append(section.text)
        body.append("")

    return "\n".join(header + body).strip() + "\n"
