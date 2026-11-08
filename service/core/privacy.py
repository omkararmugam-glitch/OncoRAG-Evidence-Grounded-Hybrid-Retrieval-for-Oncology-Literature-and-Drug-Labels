"""
Redaction and question hashing.

This module exists because of one fact about the product: there is a free-text
box on a cancer-information site, so users will type personal health
information into it. See docs/adr/0004-log-privacy.md for the decision; this
is the implementation of it.

TWO THINGS THIS MODULE IS NOT
-----------------------------
It is not de-identification. Redaction is pattern matching and it will miss an
unusual name, a rare condition that identifies someone within a small
population, or a narrative that is identifying without containing a single
matchable token. That is exactly why storing text is OFF by default and this
module's main job is `question_hash`.

It is not a security boundary. Anyone who can read the database can read
whatever was stored. Redaction reduces what is there to read; it does not
control who reads it.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

# Order matters. Longer, more specific patterns run first, so that an email
# address is redacted as an email rather than having its digits mangled by the
# number rule first and then failing to match.
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("url", re.compile(r"\bhttps?://\S+", re.IGNORECASE)),
    # Phone numbers. A phone number must LOOK like one: a leading country
    # code, bracketed area code, or at least one internal separator. Without
    # that requirement the pattern also swallowed bare digit runs - an MRN
    # like "123456789" was being redacted and then LABELLED "phone", which is
    # still redacted but reports the wrong kind, and the counts are what the
    # privacy tests assert on.
    (
        "phone",
        re.compile(
            r"(?<!\w)(?:\+\d{1,3}[\s.-]?)(?:\(?\d{2,4}\)?[\s.-]?)*\d{3,5}"
            r"(?:[\s.-]?\d{2,5})*(?!\w)"
            r"|(?<!\w)(?:\(\d{2,4}\)[\s.-]?)\d{3,5}(?:[\s.-]?\d{2,5})*(?!\w)"
            r"|(?<!\w)\d{3,5}[\s.-]\d{3,5}(?:[\s.-]?\d{2,5})*(?!\w)"
        ),
    ),
    # Dates of birth in the common written forms.
    (
        "dob",
        re.compile(
            r"\b(?:0?[1-9]|[12]\d|3[01])[/.-](?:0?[1-9]|1[0-2])[/.-](?:19|20)\d{2}\b"
            r"|\b(?:19|20)\d{2}[/.-](?:0?[1-9]|1[0-2])[/.-](?:0?[1-9]|[12]\d|3[01])\b"
        ),
    ),
    # Medical record / insurance / card numbers: a long run of digits, with or
    # without separators. Runs AFTER phone so a phone number is labelled as one.
    ("id_number", re.compile(r"(?<!\w)\d[\d\s-]{7,}\d(?!\w)")),
    # NHS-style and SSN-style groupings.
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
)

# Person names are detected only in the shapes where a name is explicitly
# ANNOUNCED. A general capitalised-word rule is unusable in this domain: it
# would redact "Hodgkin", "Gleason", "Merkel", "Ewing", "Wilms", "Kaplan" and
# every other eponym in oncology, destroying the clinical content while
# claiming to protect privacy. So this redacts "my name is X", "I am X",
# "patient X", "Mr/Mrs/Dr X" - the constructions that actually carry a
# person's identity - and the limitation is stated in the ADR rather than
# papered over.
# The LEAD-IN is matched case-insensitively with a scoped inline flag, because
# "My name is" and "my name is" are both common and a case-sensitive literal
# silently missed the capitalised form - the more likely one at the start of a
# sentence. The CAPTURED NAME stays case-SENSITIVE on purpose: under a global
# IGNORECASE flag, `[A-Z][a-z]+` matches any word, so "I am experiencing pain"
# would redact "experiencing pain" as a person's name.
_NAME_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?i:my name is|i am|i'm|this is|patient(?:'s)? name is|name[:\s]+)"
        r"\s*((?:[A-Z][a-z'\-]+\s*){1,3})"
    ),
    re.compile(r"\b(?i:mr|mrs|ms|miss|dr|prof)\.?\s+((?:[A-Z][a-z'\-]+\s*){1,3})"),
)

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class RedactionResult:
    """Redacted text plus what was removed, so the effect is measurable."""

    text: str
    counts: dict[str, int]

    @property
    def redacted_anything(self) -> bool:
        return bool(self.counts)


def normalize_question(question: str) -> str:
    """Canonical form used for hashing and cache keys.

    Lowercased and whitespace-collapsed, and NOTHING else. In particular no
    stemming, no punctuation stripping and no synonym folding: "stage II" and
    "stage 2" are different questions to this system and must not collide in
    the cache, and a hash that merged them would also over-count in the
    aggregates.
    """
    return _WHITESPACE_RE.sub(" ", question.strip().lower())


def question_hash(question: str) -> str:
    """SHA-256 of the normalized question.

    This is the default identity of a logged query. It answers "how often is
    this asked" and "did this question refuse last time" without storing what
    was asked. It is not reversible, but it IS enumerable: an attacker with a
    candidate question can confirm whether it was asked. That is an accepted
    limitation for an educational tool and is stated in the ADR.
    """
    return hashlib.sha256(normalize_question(question).encode("utf-8")).hexdigest()


def redact(text: str) -> RedactionResult:
    """Replace identifying patterns with `[REDACTED:kind]`.

    Applied to question text only when CONSOLE_LOG_QUESTION_TEXT is enabled,
    and to feedback comments always - a comment box invites "call me on ...".
    """
    if not text:
        return RedactionResult(text="", counts={})

    counts: dict[str, int] = {}
    redacted = text

    for kind, pattern in _PATTERNS:
        redacted, replacements = pattern.subn(f"[REDACTED:{kind}]", redacted)
        if replacements:
            counts[kind] = counts.get(kind, 0) + replacements

    for pattern in _NAME_PATTERNS:

        def _replace(match: re.Match[str]) -> str:
            counts["name"] = counts.get("name", 0) + 1
            return match.group(0).replace(match.group(1), "[REDACTED:name] ")

        redacted = pattern.sub(_replace, redacted)

    return RedactionResult(text=_WHITESPACE_RE.sub(" ", redacted).strip(), counts=counts)


def safe_for_log(text: str, limit: int = 120) -> str:
    """A short, redacted, control-character-free fragment for a log line.

    Used only where a fragment genuinely helps an operator - never for the
    question itself, which is logged as a hash. Control characters are removed
    because log lines are read in terminals.
    """
    cleaned = "".join(c for c in text if c.isprintable())
    return redact(cleaned).text[:limit]
