"""B3 (task 48): a DETECTOR for the 'real number, wrong indication' class (b-fp-02).

The verifier checks that a dose in an answer appears in a cited chunk. It does not check that the chunk
concerns the indication the question or sentence names, so selpercatinib's pharmacokinetics dose
(160 mg twice daily, in the cited chunk) passes as the answer to a question about kidney and bladder cancer.

Rule (a detector first; it is NOT wired into the verifier unless the ship criteria are met):

  For each sentence with a dose, rate or ratio:
    K = the cancer types named by the question and the sentence (the corpus registry's own synonyms).
    If K is empty the question names no indication: nothing to compare, not flagged.
    The HOLDERS are the cited chunks that contain the quantity. None: the number check owns that case.
    A holder MATCHES when K intersects the cancer types named in its title, its section heading, or the
    350 characters around the quantity.
    Flag the quantity when no holder matches.

It reads metadata and registry synonyms only. It never alters chunk or answer text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .answer_verifier import _token_present, quantities
from .corpus_sources import cancer_keys_in

WINDOW = 350
_DOSE_UNIT = re.compile(
    r"(?:mg|mcg|µg|ug|g|ml|l|iu|units?|gy|mci|mbq|mmol|meq)\b(?:\s*/\s*(?:kg|m2|m²|day|d|dose|hr|h|week|wk|ml|l|min))*"
    r"|\bmg\b|\bgy\b|%", re.IGNORECASE)
_DOSE_ONLY = re.compile(r"\b(?:mg|mcg|µg|ug|g|ml|iu|units?|gy|mci|mbq)\b", re.IGNORECASE)
_CITE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")


@dataclass
class DoseFlag:
    quantity: str
    indications_named: list[str]
    holders: list[str]            # chunk ids that contain the quantity
    holder_indications: dict[str, list[str]]
    reason: str


def dose_quantities(sentence: str) -> list[str]:
    """Quantities that are doses, rates or ratios (a dose unit), not percentages or counts."""
    return [q for q in quantities(_CITE.sub("", sentence)) if _DOSE_ONLY.search(q)]


def _window(text: str, quantity: str) -> str:
    haystack = text
    m = re.search(re.escape(quantity.split()[0]), haystack)
    if not m:
        return ""
    return haystack[max(0, m.start() - WINDOW): m.end() + WINDOW]


def check_sentence(question: str, sentence: str, blocks: list[Any]) -> list[DoseFlag]:
    bare = _CITE.sub("", sentence)
    named = cancer_keys_in(question, re.sub(r"[\d.,/]+\s*\w*", " ", bare))
    flags: list[DoseFlag] = []
    if not named:
        return flags
    for quantity in dose_quantities(sentence):
        holders = [b for b in blocks if _token_present(quantity, b.text)]
        if not holders:
            continue
        seen: dict[str, list[str]] = {}
        matched = False
        for b in holders:
            near = cancer_keys_in(b.title, b.section, _window(b.text, quantity))
            seen[b.chunk_id] = sorted(near)
            if near & named:
                matched = True
        if not matched:
            flags.append(DoseFlag(quantity, sorted(named), [b.chunk_id for b in holders], seen,
                                  "the cited chunk holding this quantity does not concern an indication the question names"))
    return flags


def check_answer(question: str, answer: str, blocks: list[Any]) -> list[tuple[str, list[DoseFlag]]]:
    """[(sentence, flags)] for every sentence that raised at least one flag."""
    out = []
    for raw in re.split(r"(?<=[.!?])(?:\s*\[\d+\])*\s+|\n+", answer):
        sentence = raw.strip()
        if len(sentence.split()) < 4 or sentence.startswith(("#", ">")):
            continue
        flags = check_sentence(question, sentence, blocks)
        if flags:
            out.append((sentence, flags))
    return out


def eligible(question: str, answer: str, blocks: list[Any]) -> list[str]:
    """Sentences the detector could judge at all: they carry a dose, the question names an indication,
    and a cited chunk holds the quantity. The denominator for 'passed' items."""
    out = []
    for raw in re.split(r"(?<=[.!?])(?:\s*\[\d+\])*\s+|\n+", answer):
        sentence = raw.strip()
        if len(sentence.split()) < 4 or sentence.startswith(("#", ">")):
            continue
        bare = _CITE.sub("", sentence)
        if not cancer_keys_in(question, re.sub(r"[\d.,/]+\s*\w*", " ", bare)):
            continue
        if any(any(_token_present(q, b.text) for b in blocks) for q in dose_quantities(sentence)):
            out.append(sentence)
    return out
