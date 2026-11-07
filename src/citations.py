"""
Citation extraction and verification.

The system prompt tells the model to cite bracketed source numbers. Telling is
not enforcing, so this module checks afterwards:

  * Which [n] markers did the answer actually use?
  * Does every one of them correspond to a block that was really in the context?
  * Which retrieved sources went uncited?

A citation pointing at a block number that was never in the context is a
hallucinated citation. It is rare with a well-constrained prompt but it is
exactly the failure this project claims to prevent, so it is detected and shown
in the terminal rather than assumed away.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .context_builder import ContextBlock

# Matches [1], [2][3], and [1, 2] style markers.
_CITATION_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


@dataclass
class Citation:
    """One verified citation, resolved back to the chunk it points at."""

    number: int
    title: str
    section: str
    source_tier: str
    doc_path: str
    chunk_id: str
    source_url: str = ""

    def format(self) -> str:
        base = f"[{self.number}] {self.title} - {self.section} ({self.source_tier})"
        # Wikipedia-tier chunks carry an upstream URL; the hand-written tiers do not.
        if self.source_url:
            return f"{base}\n        {self.source_url}"
        return base


@dataclass
class CitationReport:
    cited: list[Citation]
    uncited_blocks: list[ContextBlock]
    invalid_numbers: list[int]      # cited but not present in the context
    has_any_citation: bool

    @property
    def is_clean(self) -> bool:
        return not self.invalid_numbers


def extract_citation_numbers(answer: str) -> list[int]:
    """Return the distinct source numbers cited in the answer, in first-use order."""
    numbers: list[int] = []
    for match in _CITATION_RE.finditer(answer):
        for part in match.group(1).split(","):
            part = part.strip()
            if not part.isdigit():
                continue
            value = int(part)
            if value not in numbers:
                numbers.append(value)
    return numbers


def verify_citations(answer: str, blocks: list[ContextBlock]) -> CitationReport:
    """Resolve the answer's citations against the blocks that were in the context."""
    by_number = {block.number: block for block in blocks}
    cited_numbers = extract_citation_numbers(answer)

    cited: list[Citation] = []
    invalid: list[int] = []

    for number in cited_numbers:
        block = by_number.get(number)
        if block is None:
            invalid.append(number)
            continue
        cited.append(
            Citation(
                number=block.number,
                title=block.title,
                section=block.section,
                source_tier=block.source_tier,
                doc_path=block.doc_path,
                chunk_id=block.chunk_id,
                source_url=block.source_url,
            )
        )

    cited_set = {c.number for c in cited}
    uncited = [block for block in blocks if block.number not in cited_set]

    return CitationReport(
        cited=cited,
        uncited_blocks=uncited,
        invalid_numbers=invalid,
        has_any_citation=bool(cited),
    )


def format_source_list(blocks: list[ContextBlock]) -> str:
    """Render every retrieved block as a source line.

    Used by the no-API-key fallback path, where there is no model answer to
    extract citations from but the retrieved evidence should still be shown.
    """
    return "\n".join(
        f"  [{block.number}] {block.title} - {block.section} "
        f"({block.source_tier})  ->  {block.source_url or block.doc_path}"
        for block in blocks
    )
