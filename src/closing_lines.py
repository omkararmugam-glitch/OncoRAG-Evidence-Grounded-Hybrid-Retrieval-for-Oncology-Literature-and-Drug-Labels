"""
Normalise the system's own closing lines in a generated answer.

THREE DEFECTS, each seen in a stored answer, each about the fixed text the
system itself requires and never about a claim:

  duplicate        the model wrote a required line twice. (held-out `hnum-15`:
                   the oncology line after the clinical section AND after the
                   practical example.)
  fragment         the model's output was cut by the token limit part-way
                   through a required line. `_ensure_disclaimers` matches
                   exactly, saw the line "missing", and appended a full copy,
                   leaving the cut-off one beside it. (safety review: the trial
                   line ends "...The eligibility criteria listed are each
                   study's", a blank line, then the whole line.)
  disclaimer-only  a section with a heading and nothing in it but a required
                   line. (original suite `rec-09`: "What the Research
                   Literature Reports" held only the research line, because
                   the model had nothing to report there.)

WHAT THIS MAY AND MAY NOT TOUCH. It removes only text that is, character for
character, a copy or a truncated copy of one of the system's required lines,
and sections left holding nothing else. It never edits, reorders or removes a
sentence of prose, and it never adds a line: adding stays with
`RAGPipeline._ensure_disclaimers`, which runs after this and restores any
required line the answer ends up without. Every change is returned as a note
so the caller can record it on the answer object.

NOT HANDLED, stated rather than guessed at: a fragment that starts part-way
along a line of prose rather than on a line of its own. The prompt puts the
required lines on their own line, and removing text from inside a prose line
would be an edit to prose.
"""

from __future__ import annotations

import re

MIN_FRAGMENT = 24            # characters of a line that make a prefix meaningful
_HEADING = re.compile(r"(?m)^##\s.*$")


def _tidy(text: str) -> str:
    """Collapse the blank lines a removal leaves, without touching prose."""
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n") + ("\n" if text.endswith("\n") else "")


def _drop_fragments(text: str, lines: list[str], notes: list[str]) -> str:
    kept: list[str] = []
    for row in text.split("\n"):
        stripped = row.strip()
        owner = next((line for line in lines
                      if len(stripped) >= MIN_FRAGMENT
                      and len(stripped) < len(line)
                      and line.startswith(stripped)), None)
        if owner is not None:
            notes.append("removed a truncated copy of the required line "
                         f"'{owner[:40]}...' ({len(stripped)} of {len(owner)} "
                         "characters)")
            continue
        kept.append(row)
    return "\n".join(kept)


def _drop_duplicates(text: str, lines: list[str], notes: list[str]) -> str:
    for line in lines:
        first = text.find(line)
        if first < 0 or text.count(line) < 2:
            continue
        head, tail = text[: first + len(line)], text[first + len(line):]
        copies = tail.count(line)
        notes.append(f"removed {copies} repeated cop{'y' if copies == 1 else 'ies'}"
                     f" of the required line '{line[:40]}...'")
        text = head + tail.replace(line, "")
    return text


def _drop_disclaimer_only_sections(text: str, lines: list[str],
                                   notes: list[str]) -> str:
    matches = list(_HEADING.finditer(text))
    if not matches:
        return text
    pieces: list[str] = [text[: matches[0].start()]]
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        heading, body = match.group(0), text[match.end(): end]
        remainder = body
        for line in lines:
            remainder = remainder.replace(line, "")
        had_line = any(line in body for line in lines)
        if had_line and not remainder.strip() and "sources" not in heading.lower():
            notes.append(f"removed the section '{heading.strip()}', which held "
                         "only a required closing line")
            continue
        pieces.append(heading + body)
    return "".join(pieces)


def normalize(text: str, lines: list[str]) -> tuple[str, list[str]]:
    """Return (text, notes). Idempotent; byte-identical when nothing applies."""
    notes: list[str] = []
    lines = [line for line in dict.fromkeys(lines) if line]
    out = _drop_fragments(text, lines, notes)
    out = _drop_duplicates(out, lines, notes)
    out = _drop_disclaimer_only_sections(out, lines, notes)
    if not notes:
        return text, []
    return _tidy(out), notes
