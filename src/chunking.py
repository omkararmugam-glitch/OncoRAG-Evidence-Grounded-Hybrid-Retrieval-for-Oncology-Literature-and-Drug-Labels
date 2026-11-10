"""
Section-aware chunking.

Naive RAG implementations slice the raw text every N characters. That routinely
cuts a sentence in half and, worse, merges the tail of "Contraindications" with
the head of "Adverse Reactions" into one chunk - exactly the kind of blend that
produces a confidently wrong answer on a drug label.

So chunking here happens in two passes:

  Pass 1 - structural split. The markdown is split on headings (#, ##, ###...),
           producing one logical section per heading with its heading path kept
           as metadata. A section boundary is therefore never crossed.

  Pass 2 - size split. Any section longer than `chunk_size_tokens` is further
           divided into overlapping windows, splitting on paragraph and sentence
           boundaries where possible so a chunk rarely ends mid-sentence. The
           overlap carries context across the seam.

Sizes are expressed in tokens rather than characters. We approximate a token
with a whitespace-delimited word, which is close enough for budgeting against
the MiniLM encoder's 256-token window while keeping this module free of a
tokenizer dependency. CHUNK_SIZE_TOKENS in the config is the single knob.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any

from .config import CONFIG, Config
from .ingestion import Document
from .section_patterns import (
    classify_section,
    promote_inline_sections,
    strip_provenance_header,
)

# A markdown ATX heading: 1-6 hashes followed by a space.
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
# Sentence-ish boundary: end punctuation followed by whitespace.
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Chunk:
    """A retrievable unit of text plus everything needed to cite it."""

    chunk_id: str        # "<document_id>::<index>"
    document_id: str
    source_tier: str
    title: str           # document title
    section: str         # heading path, e.g. "Warnings and Precautions"
    # The body ONLY. This is what the context builder shows the LLM, so the
    # prompt is not padded with a repeated "TITLE - Section." header on every
    # block - that is redundant noise the model has to read past.
    text: str
    doc_path: str
    token_count: int
    # Metadata passthrough only - the chunking ALGORITHM is untouched by this.
    source_url: str = ""
    # CONTEXTUAL PREFIXING: "{title}. {section}. {body}". This - not `text` -
    # is what gets embedded and BM25-tokenized, so a chunk carries its document
    # and section identity into the index even when the body never names them.
    # Defaulted so an index built before this field existed still loads;
    # `for_indexing()` falls back to `text` in that case.
    indexed_text: str = ""
    # Which structural family this chunk's heading belongs to, and which
    # canonical role inside it - "medical:dosage", "case_law:holding",
    # "contract:termination", or "generic" when the heading matches none.
    # See src/section_patterns.py. Metadata only: nothing in retrieval reads
    # it, so an index built before this field existed still loads and still
    # scores identically. It is what lets a cross-domain answer say which
    # KIND of section a claim came from, not just which document.
    section_role: str = "generic"

    def for_indexing(self) -> str:
        """Text used for embedding and BM25. Falls back for older indexes."""
        return self.indexed_text or self.text

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(payload: dict[str, Any]) -> "Chunk":
        return Chunk(**payload)


def count_tokens(text: str) -> int:
    """Approximate token count. Whitespace words are close enough for budgeting."""
    return len(text.split())


def split_into_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into (heading_path, body) pairs.

    The heading path joins ancestors with " > " so a chunk from a nested heading
    still says which top-level section it came from, e.g.
    "Dosage and Administration > Renal impairment".

    The H1 is treated as the document title, not as a section, and is left out
    of the path - it is already carried separately on every chunk, and repeating
    it would make every section read
    "METFORMIN HYDROCHLORIDE > Contraindications".

    Any preamble before the first heading is returned under an "Introduction"
    section so that no text is silently dropped.
    """
    sections: list[tuple[str, str]] = []
    heading_stack: list[str] = []
    current_path = "Introduction"
    buffer: list[str] = []

    def flush(path: str) -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((path, body))
        buffer.clear()

    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            flush(current_path)
            level = len(match.group(1))
            heading = match.group(2).strip()
            # Pop deeper-or-equal headings, then push this one.
            del heading_stack[level - 1:]
            while len(heading_stack) < level - 1:
                heading_stack.append("")
            heading_stack.append(heading)
            # Skip index 0 (the H1 / document title). If a document has only an
            # H1 so far, the body under it is still "Introduction".
            current_path = " > ".join(h for h in heading_stack[1:] if h) or "Introduction"
        else:
            buffer.append(line)

    flush(current_path)
    return sections


def _split_oversized(body: str, chunk_size: int, overlap: int) -> list[str]:
    """Window a too-long section into overlapping pieces.

    Splits on paragraphs first, and falls back to sentences for any single
    paragraph that is itself larger than the budget, so windows land on natural
    boundaries instead of mid-word.
    """
    def hard_split(text: str) -> list[str]:
        """Last-resort split on word boundaries.

        Sentence splitting fails on text with no terminal punctuation - markdown
        tables, bullet lists and long definition blocks are all common examples
        in these documents. Without this fallback such a block comes through as
        a single oversized unit, and because the packing loop below always
        admits the first unit of a window, it would be emitted whole. That
        silently overflows the encoder's 256-token window, so the tail of the
        chunk is truncated at embedding time and never actually indexed.
        """
        # LINES FIRST. A markdown table or a bullet list is one paragraph
        # with no blank line in it, so an oversized one arrives here - and
        # `text.split()` turned every newline into a space, flattening
        #
        #     | Response Category | Definition |
        #     | --- | --- |
        #     | CRMRD- | If studied pretreatment, CR with negativity ... |
        #
        # into a single line with no row boundaries. 353 chunks in the index
        # differed from their document by exactly that. A reader given
        # "| 50 mg | daily | | 100 mg | weekly |" has to infer where one row
        # ends, and pairing the wrong dose with the wrong schedule is a dosing
        # error - which is the transform the data-fidelity invariants forbid.
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) > 1:
            pieces: list[str] = []
            current: list[str] = []
            tokens = 0
            for line in lines:
                size = count_tokens(line)
                if current and tokens + size > chunk_size:
                    pieces.append("\n".join(current))
                    current, tokens = [], 0
                current.append(line)
                tokens += size
            if current:
                pieces.append("\n".join(current))
            # A single line that is itself over budget still needs splitting by
            # word; recursing on it is the only case where newlines are lost,
            # and there are none left to lose.
            return [
                piece
                for item in pieces
                for piece in (
                    hard_split(item) if count_tokens(item) > chunk_size
                    and len(item.splitlines()) == 1
                    else [item]
                )
            ]

        words = text.split()
        return [
            " ".join(words[i : i + chunk_size])
            for i in range(0, len(words), chunk_size)
        ]

    units: list[str] = []
    for paragraph in re.split(r"\n\s*\n", body):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if count_tokens(paragraph) <= chunk_size:
            units.append(paragraph)
            continue

        sentences = _SENTENCE_RE.split(paragraph)
        current: list[str] = []
        for sentence in sentences:
            current.append(sentence)
            if count_tokens(" ".join(current)) >= chunk_size:
                units.append(" ".join(current).strip())
                current = []
        if current:
            units.append(" ".join(current).strip())

    # Any unit still over budget had no usable sentence boundary; break it up.
    units = [
        piece
        for unit in units
        for piece in (hard_split(unit) if count_tokens(unit) > chunk_size else [unit])
    ]

    # Greedily pack units into windows, then step back by `overlap` tokens so
    # consecutive chunks share context across the seam.
    chunks: list[str] = []
    index = 0
    while index < len(units):
        window: list[str] = []
        tokens = 0
        cursor = index
        while cursor < len(units):
            unit_tokens = count_tokens(units[cursor])
            if tokens and tokens + unit_tokens > chunk_size:
                break
            window.append(units[cursor])
            tokens += unit_tokens
            cursor += 1

        chunks.append("\n\n".join(window).strip())
        if cursor >= len(units):
            break

        # Walk backwards from the window end to build the overlap, then resume
        # there. max(index + 1, ...) guarantees forward progress, so the loop
        # can never spin on a single oversized unit.
        back = 0
        overlap_tokens = 0
        while back < len(window) - 1 and overlap_tokens < overlap:
            overlap_tokens += count_tokens(window[-1 - back])
            back += 1
        index = max(index + 1, cursor - back)

    return [c for c in chunks if c]


def chunk_document(document: Document, config: Config = CONFIG) -> list[Chunk]:
    """Turn one Document into a list of Chunks."""
    # PASS 0 - inline clause labels. Contracts and statutes mark their sections
    # inline ("12. GOVERNING LAW.") rather than with markdown headings, so
    # without this the structural split below sees one undifferentiated block
    # and windows it by size - producing exactly the chunk that ends in
    # Termination and begins in Indemnification.
    #
    # This is a no-op for every tier that was here before: the promotion only
    # runs for tiers whose family list includes `contract`, and the medical
    # tiers' does not. See section_patterns.TIER_FAMILIES.
    # The legal tiers carry a long provenance stanza that would otherwise be
    # indexed as a ~97-token chunk and cited as though it were content. Scoped
    # to those tiers so medical chunk boundaries are untouched - see
    # section_patterns.strip_provenance_header for the full argument.
    text = strip_provenance_header(document.text, document.source_tier)
    text = promote_inline_sections(text, document.source_tier)
    sections = split_into_sections(text)

    # Merge a section too small to stand alone into the following section - but
    # ONLY when that section is its own CHILD ("Dosage" intro + "Dosage >
    # Adults"), where labelling the result with the parent's path is accurate.
    #
    # It used to merge into whatever came next and keep the SMALL section's
    # path. When the next section was a sibling, that mislabelled its entire
    # content. Measured on the NSCLC professional summary: a 17-word leftover of
    # "First-Line Therapy" absorbed the whole next section, so SECOND-line
    # options were indexed under a first-line heading and the model reported
    # second-line drugs as first-line options. A short chunk under its own
    # heading is better than a full chunk under someone else's.
    merged: list[tuple[str, str]] = []
    carry_path: str | None = None
    carry_body: list[str] = []
    for path, body in sections:
        if carry_body:
            if carry_path and path.startswith(carry_path + " > "):
                body = "\n\n".join(carry_body + [body])
                path = carry_path
            else:
                merged.append((carry_path or "Introduction", "\n\n".join(carry_body)))
            carry_body, carry_path = [], None
        if count_tokens(body) < config.min_chunk_tokens:
            carry_path, carry_body = path, [body]
            continue
        merged.append((path, body))
    if carry_body:  # trailing small section: keep it rather than lose the text
        merged.append((carry_path or "Introduction", "\n\n".join(carry_body)))

    chunks: list[Chunk] = []
    for path, body in merged:
        pieces = (
            [body]
            if count_tokens(body) <= config.chunk_size_tokens
            else _split_oversized(
                body, config.chunk_size_tokens, config.chunk_overlap_tokens
            )
        )
        for piece in pieces:
            index = len(chunks)
            chunks.append(
                Chunk(
                    chunk_id=f"{document.document_id}::{index}",
                    document_id=document.document_id,
                    source_tier=document.source_tier,
                    title=document.title,
                    section=path,
                    # Body only. The identifying prefix lives in indexed_text
                    # below, so the LLM's context is not padded with a repeated
                    # "TITLE - Section." header on every single block.
                    text=piece,
                    doc_path=document.path,
                    token_count=count_tokens(piece),
                    source_url=document.source_url,
                    # Contextual prefix, index-side only. The title carries the
                    # rare, discriminating token (a drug name); the section
                    # carries the structural role. Neither is reliably present
                    # in the body itself.
                    indexed_text=f"{document.title}. {path}. {piece}",
                    section_role=classify_section(path, document.source_tier).label,
                )
            )

    return chunks


def chunk_documents(documents: list[Document], config: Config = CONFIG) -> list[Chunk]:
    chunks: list[Chunk] = []
    for document in documents:
        chunks.extend(chunk_document(document, config))
    return chunks
