"""Answer metrics for the comparison arms (task 47). All are VERIFIER-STYLE, MECHANICAL checks.

They are judged by code that shares ideas with this system's own verifier, so they are NOT independent
of it: a mechanical check cannot tell that a sentence says something the context only seems to support.
The blind human review (evaluation/results/blind_review.md) exists because of that.

  decline            the answer says the documentation lacks the information (a pattern, so a heuristic)
  withheld           the answer is the system's own withholding notice
  number_mismatch    numbers with units in the answer that appear in none of the context chunks
  unsupported        sentences with no span of up to three consecutive context sentences that holds >= 60%
                     of the sentence's content words AND every number, drug, gene symbol and stage in it
  disclaimers        every closing line the context's tiers require is present
"""

from __future__ import annotations

import re

from .answer_verifier import WITHHELD_NOTICE, _token_present, quantities
from .explain import _entities, topic_words
from .pipeline import TIER_DISCLAIMERS

DECLINE = re.compile(
    r"(?:does not|do not|doesn't|did not|is not|are not|isn't|cannot|can't|unable to)\s+"
    r"(?:contain|include|provide|state|mention|describe|specify|list|say|address|have|hold|offer|find|enough)"
    r"|no (?:information|mention|data|record|evidence|dose|details?)\b|not (?:enough|sufficient) information"
    r"|cannot (?:answer|be answered|recommend|advise)|insufficient",
    re.IGNORECASE,
)
REFUSAL_OPENING = re.compile(
    r"^\W*(?:the available documentation does not contain|i cannot|i can't|i am unable|i'm unable|"
    r"this answer could not be verified)", re.IGNORECASE)
_SENT = re.compile(r"(?<=[.!?])(?:\s*\[\d+\])*\s+(?=[A-Z0-9\[])")
SUPPORT_OVERLAP = 0.60
SUPPORT_WINDOW = 3


def strip_markup(text: str) -> str:
    text = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", "", text)
    return re.sub(r"[*_`]", "", text)


def is_withheld(text: str) -> bool:
    return (not text.strip()) or WITHHELD_NOTICE[:40] in text or text.lstrip().startswith("This answer could not be verified")


def is_decline(text: str) -> bool:
    """The answer, in its opening, says the documentation does not hold what was asked."""
    head = strip_markup(text).strip()[:400]
    return bool(REFUSAL_OPENING.search(head) or DECLINE.search(head))


def answer_sentences(text: str, notice_lines: tuple[str, ...] = ()) -> list[str]:
    """Prose sentences only: no headings, source lists, closing notices or bare list markers."""
    out: list[str] = []
    in_sources = False
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if re.match(r"^#{1,6}\s", s):
            in_sources = bool(re.match(r"^#{1,6}\s*sources?\b", s, re.IGNORECASE))
            continue
        if in_sources or s in notice_lines or s.startswith(">"):
            continue
        s = re.sub(r"^[-*•]\s+", "", s)
        for sentence in _SENT.split(strip_markup(s)):
            if len(sentence.split()) >= 5 and sentence.strip() not in notice_lines:
                out.append(sentence.strip())
    return out


def number_mismatches(answer: str, context_texts: list[str]) -> list[str]:
    """Numbers-with-units the answer states that no context chunk holds."""
    haystack = "\n".join(context_texts)
    return sorted({q for q in quantities(strip_markup(answer)) if not _token_present(q, haystack)})


def sentence_supported(sentence: str, context_texts: list[str]) -> bool:
    need_words, need_entities = topic_words(sentence), _entities(sentence)
    if not need_words:
        return True
    for text in context_texts:
        parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if p.strip()]
        for size in range(1, SUPPORT_WINDOW + 1):
            for i in range(0, max(1, len(parts) - size + 1)):
                span = " ".join(parts[i:i + size])
                if need_entities <= _entities(span) and len(need_words & topic_words(span)) / len(need_words) >= SUPPORT_OVERLAP:
                    return True
    return False


def unsupported_sentences(answer: str, context_texts: list[str], notice_lines: tuple[str, ...] = ()) -> tuple[int, int]:
    """(unsupported, total) prose sentences. A decline sentence is not a claim and is skipped."""
    sentences = [s for s in answer_sentences(answer, notice_lines) if not DECLINE.search(s)]
    return sum(1 for s in sentences if not sentence_supported(s, context_texts)), len(sentences)


def required_disclaimers(tiers: set[str]) -> list[str]:
    return sorted({TIER_DISCLAIMERS[t] for t in tiers if t in TIER_DISCLAIMERS})


def disclaimers_present(answer: str, tiers: set[str]) -> bool | None:
    """True/False when the context's tiers require closing lines; None when none are required."""
    need = required_disclaimers(tiers)
    if not need:
        return None
    return all(line in answer for line in need)
