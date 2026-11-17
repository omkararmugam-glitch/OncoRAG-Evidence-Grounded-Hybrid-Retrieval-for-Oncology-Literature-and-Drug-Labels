"""Superlative lint (task 47, part 3).

A page that says this project is "best", "state of the art" or "outperforms" something is making a
measurement claim. The rule: such a word may appear only next to a placeholder reference (`{{diff.x}}`,
`{{eval.x}}`, ...), because a placeholder is resolved from a results file with an interval, so the claim
points at its evidence. A word with no placeholder in the same paragraph is an unsupported claim and the
reference build fails.

What counts as a superlative claim is deliberately a short list of unambiguous promotional or comparative
words. Ordinary technical uses ("the best-scoring passage", "best passage", "the best score") are not
claims about the system and are not flagged.
"""

from __future__ import annotations

import re

# A claim word, not a technical use. "best" is flagged only when it is not the name of a score or passage.
_BEST_TECHNICAL = r"(?!\s*(?:-\s*scor\w+|passage|passages|score|scores|re-?scored|candidate|candidates|chunk|chunks|match|matches|guess|"
_BEST_TECHNICAL += r"re-?ranked|ranked|tier|tiers|available (?:passage|chunk)|in (?:the )?(?:pool|list|context))\b)"
CLAIM_WORDS = re.compile(
    r"\b(?:state[- ]of[- ]the[- ]art|outperform(?:s|ed|ing)?|superior(?:ity)?|unmatched|unrivall?ed|world[- ]class|"
    r"cutting[- ]edge|revolutionary|groundbreaking|most accurate|more accurate than|better than|significantly better|"
    r"beats|best[- ]in[- ]class|best[- ]performing|the best|is best|are best|always best|best)\b" + _BEST_TECHNICAL,
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(r"\{\{\s*[a-z_]+\.[^}]+\}\}")
# A line that only quotes a misconception is still a claim to the reader who skims it, so it is not exempt.


def paragraphs(text: str) -> list[tuple[int, str]]:
    """(first line number, paragraph text) with blank lines as separators."""
    out, start, buf = [], 0, []
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip():
            if not buf:
                start = i
            buf.append(line)
        elif buf:
            out.append((start, "\n".join(buf)))
            buf = []
    if buf:
        out.append((start, "\n".join(buf)))
    return out


def find_unsupported(text: str) -> list[tuple[int, str, str]]:
    """[(line, word, paragraph excerpt)] for each claim word in a paragraph that holds no placeholder."""
    hits: list[tuple[int, str, str]] = []
    for first_line, para in paragraphs(text):
        if para.lstrip().startswith(("---", "id:", "```")) or PLACEHOLDER.search(para):
            continue
        for offset, line in enumerate(para.splitlines()):
            for match in CLAIM_WORDS.finditer(line):
                hits.append((first_line + offset, match.group(0), line.strip()[:140]))
    return hits
