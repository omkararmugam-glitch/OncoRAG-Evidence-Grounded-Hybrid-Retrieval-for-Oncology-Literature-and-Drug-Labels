"""
Part 2: extraction artifacts - detect, classify, and never auto-correct.

WHAT COUNTS AS DAMAGE, AND WHO DECIDES
--------------------------------------
The hard part of this check is not finding odd tokens. It is deciding which
odd tokens are the cleaner's fault. An oncology corpus is full of strings no
dictionary contains - `osimertinib`, `CRMRD`, `pTisN0M0`, `9-ING-41` - and a
spell-checker flags all of them. Flagging 40,000 drug names to find 200 real
defects produces a report nobody reads.

So the oracle here is NOT a dictionary. It is THE RAW SOURCE. A token in the
cleaned document that appears nowhere in the bytes it was cleaned from did not
come from the source, and the only thing that can have produced it is the
cleaner. That is a stronger test than a word list in three ways:

  * it knows every drug name, gene symbol and accession in the corpus, for
    free, because they are in the source;
  * it settles British against American spelling by definition - whichever the
    source wrote is correct, which is exactly what the project's first
    invariant requires;
  * it cannot propose a correction, because it has no notion of a correct
    spelling. It can only say "the source does not say this", which is the
    only claim an audit is entitled to make.

A dictionary-based pass was considered and rejected for those reasons; the
report says so, because substituting a different method than the one asked for
is a decision a reader should see rather than discover.

Shape classification then explains HOW a token that is not in the source came
to exist: two words fused, one word split, a hyphenated line break left in, a
mojibake sequence, a ligature. Anything that matches no shape is reported as
`unclassified` rather than quietly dropped.

NOTHING HERE MODIFIES A DOCUMENT. The scanner reports; fixes go into the
cleaner that produced the damage, and then the document is rebuilt from source.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .fidelity import (
    CleanedDocument,
    fold_hyphens,
    load_cleaned,
    raw_view,
    resolve_raw,
    source_of,
    words,
)

# --------------------------------------------------------------------------
# Character-level damage: visible without reference to any source
# --------------------------------------------------------------------------
REPLACEMENT_CHAR = "�"

# Sources whose raw bytes are markup, where stripping tags gives a second,
# word-spaced reading of the same text. A JSON record has no tags, so that
# reading would just be the record itself - field names included.
MARKUP_SOURCES = frozenset({"europepmc", "dailymed", "pdq", "medlineplus"})

# UTF-8 bytes decoded as cp1252 and re-encoded. "â€™" is U+2019 gone through
# that round trip; "Ã©" is U+00E9. The giveaway is a Latin-1 capital followed
# by a character from the C1/punctuation ranges, which no English or clinical
# text produces on purpose.
_MOJIBAKE_RE = re.compile(
    r"[ÂÃâ][\u0080-¿–—‘-”€œ\u009d]"
)

# Typographic ligatures. A PDF or HTML extractor emits these where the font had
# a single glyph; they tokenise as a word nothing else matches.
_LIGATURES = {
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl",
    "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st",
}
_LIGATURE_RE = re.compile("[" + "".join(_LIGATURES) + "]")

# A hyphen followed by whitespace inside what was one word: "treat- ment".
# Requires lower-case either side, so "HER2- positive" and a dash between
# clauses are not swept up.
# A SUSPENDED HYPHEN is correct English, not a broken word: "pre- or
# post-treatment", "up- and down-regulated", "fore- and hind-limbs". The
# conjunction after the hyphen is what distinguishes it from "treat- ment".
_SUSPENDED = r"or|and|nor|to|versus|vs"
_HYPHEN_BREAK_RE = re.compile(
    r"\b([a-z]{2,})-\s+(?!(?:" + _SUSPENDED + r")\b)([a-z]{2,})\b"
)

_HTML_ENTITY_RE = re.compile(r"&(?:[a-zA-Z][a-zA-Z0-9]{1,9}|#\d{1,5}|#x[0-9a-fA-F]{1,5});")
_LEFTOVER_TAG_RE = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]{0,120})?/?>")
_WIKI_MARKUP_RE = re.compile(r"\{\{|\}\}|\[\[|\]\]|^\s*\{\||\|\}", re.MULTILINE)
_DOUBLED_PUNCT_RE = re.compile(r"([,;:!?])\s*\1|\.\.(?!\.)|\s+[,;:.](?=\s|$)")
_EMPTY_BRACKET_RE = re.compile(r"\(\s*[,;:\-–—]*\s*\)|\[\s*[,;:\-–—]*\s*\]")
_ORPHAN_BULLET_RE = re.compile(r"^\s*(?:[-*•·]\s*)+$", re.MULTILINE)
_REFERENCE_MARKER_RE = re.compile(r"\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]")
_URL_RE = re.compile(r"https?://\S+|www\.[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)

# Characters whose loss changes meaning. Invariant 2 forbids normalising them,
# so the check is that they SURVIVE, never that they are rewritten.
MEANINGFUL_CHARS = {
    "≥": "greater-than-or-equal",
    "≤": "less-than-or-equal",
    "−": "minus",
    "±": "plus-minus",
    "²": "superscript-two",
    "³": "superscript-three",
    "µ": "micro",
    "α": "alpha", "β": "beta", "γ": "gamma", "κ": "kappa",
    "λ": "lambda", "μ": "mu", "σ": "sigma", "χ": "chi",
    "Δ": "Delta", "Ω": "Omega",
}


@dataclass
class Artifact:
    kind: str
    document: str
    tier: str
    source: str
    token: str
    context: str
    verdict: str = "extraction damage"
    note: str = ""


# Curly and straight forms of the same mark. Folding them for COMPARISON only
# - nothing is rewritten in any document - stops "Latinas\u2019" in a source
# from making "Latinas'" in a document look invented.
_UNKNOWN_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9\u2019'-]{2,}")

_QUOTE_FOLD = {
    "\u2019": "'", "\u2018": "'", "\u02bc": "'",
    "\u201c": '"', "\u201d": '"',
}


def fold_quotes(text: str) -> str:
    for source, target in _QUOTE_FOLD.items():
        text = text.replace(source, target)
    return text


def _context(text: str, at: int, width: int = 110) -> str:
    start = max(0, at - width // 3)
    return re.sub(r"\s+", " ", text[start:start + width]).strip()


def _finditer_contexts(pattern: re.Pattern[str], text: str, limit: int = 6):
    for count, match in enumerate(pattern.finditer(text)):
        if count >= limit:
            return
        yield match.group(0), _context(text, match.start())


# --------------------------------------------------------------------------
# Shape classification for a token the source does not contain
# --------------------------------------------------------------------------
def classify_unknown(
    token: str,
    raw_vocabulary: set[str],
    squashed_tokens: frozenset[str] | set[str] = frozenset(),
) -> tuple[str, str]:
    """Explain a cleaned token that is absent from its raw source.

    Returns (kind, note). The point of the shapes is that each one names a
    different bug in a cleaner, so the report routes to a fix rather than to a
    list of strange words.
    """
    lowered = token.lower()

    # A HYPHENATION VARIANT, not damage. The source writes "CYP1A2-," or
    # "ACSL4-mediated" with its own hyphenation; the document's token is the
    # same characters. 57 of 61 sampled `unclassified` findings were this, and
    # invariant 1 says a source's own spelling is left alone.
    #
    # TOKEN-ALIGNED, not a substring search. Two adjacent source words are
    # always contiguous in a squashed source - "-20 degC" + "Store thawed"
    # contains "cstore" - so a substring test relabels every FUSION as a
    # variant and silently empties the fused_words bucket.
    if squashed_tokens:
        squashed_token = re.sub(r"[^a-z0-9]", "", lowered)
        if len(squashed_token) >= 4 and squashed_token in squashed_tokens:
            return "hyphenation_variant", "same characters as a source token"

        # A HYPHENATED COMPOUND whose every part the source has.
        # "ACSL4-mediated" -> "acsl4" + "mediated". The source writes this
        # compound and the document hyphenates it differently, which invariant
        # 1 says to leave alone.
        #
        # Requiring a hyphen is what keeps this from excusing a fusion:
        # "CStore" has nothing to split on, so it stays in the report, which
        # is correct - it is "-20 degC" run into "Store thawed".
        if "-" in lowered:
            parts = [part for part in lowered.split("-") if part]
            # A PURELY NUMERIC part is free. "COVID-19", "ICAM-1",
            # "RPMI-1640" and "LN-18" are source identifiers whose number is
            # not a word the source has to contain separately, and requiring
            # it left 785 of them in `unclassified` - where a hand-labelled
            # sample of 61 had found 57 such tokens benign.
            #
            # "CTumor-bearing" still fails, because "ctumor" is not a source
            # word: it is the fusion of "37 degC" and "Tumor-bearing mice".
            if len(parts) > 1 and all(
                part.isdigit()
                or part in raw_vocabulary
                or part in squashed_tokens
                for part in parts
            ):
                return ("hyphenation_variant",
                        "a hyphenated compound of source words")

    # Two words run together: the join is invisible in lower case, so look for
    # any split point where BOTH halves are source words. "breastcancer",
    # "abnormalitiesgrading".
    for cut in range(3, len(lowered) - 2):
        left, right = lowered[:cut], lowered[cut:]
        if left in raw_vocabulary and right in raw_vocabulary:
            return "fused_words", f"{left} + {right}"

    # A ligature or a replacement character inside the token.
    if _LIGATURE_RE.search(token):
        return "ligature", "typographic ligature inside a word"
    if REPLACEMENT_CHAR in token:
        return "replacement_char", "U+FFFD inside a word"
    if _MOJIBABE_GUARD(token):
        return "mojibake", "cp1252 round-trip sequence inside a word"

    # A token that is a source word with a stray character attached.
    stripped = re.sub(r"[^a-z0-9]", "", lowered)
    if stripped and stripped != lowered and stripped in raw_vocabulary:
        return "stray_character", f"{token!r} -> {stripped!r}"

    return "unclassified", ""


def _MOJIBABE_GUARD(token: str) -> bool:
    return bool(_MOJIBAKE_RE.search(token))


def split_word_candidates(
    paragraph: str,
    raw_vocabulary: set[str],
    generated: frozenset[str] = frozenset(),
) -> list[tuple[str, str]]:
    """Adjacent tokens whose concatenation is a source word and which are not
    source words themselves: "che motherapy".

    Both halves must be unknown. Requiring that is what keeps "lung cancer"
    out of the report when "lungcancer" happens to appear somewhere.
    """
    found: list[tuple[str, str]] = []
    tokens = re.findall(r"[A-Za-z]{2,}", paragraph)
    for left, right in zip(tokens, tokens[1:]):
        lowered_left, lowered_right = left.lower(), right.lower()
        if lowered_left in raw_vocabulary or lowered_right in raw_vocabulary:
            continue
        # A word the cleaner writes itself is not a half of a split source
        # word: "Overall status" is a label, not damaged "overallstatus".
        if lowered_left in generated or lowered_right in generated:
            continue
        if (lowered_left + lowered_right) in raw_vocabulary:
            found.append((f"{left} {right}", lowered_left + lowered_right))
    return found


# --------------------------------------------------------------------------
# Duplication
# --------------------------------------------------------------------------
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]")


def duplicate_blocks(doc: CleanedDocument, min_words: int = 12) -> list[tuple[int, str]]:
    """Paragraphs and sentences repeated verbatim inside one document.

    A repeated paragraph is usually a cleaner that emitted a section twice -
    an FDA label's Highlights block copied into the body, a PDQ summary whose
    "About This Summary" ran in two places. Repetition inflates a chunk's term
    frequencies and can make one passage dominate retrieval.
    """
    # Paragraphs and sentences are counted SEPARATELY. Sharing one counter
    # made a paragraph that is a single sentence score 2 - once at each level -
    # so every such paragraph was reported as repeated. That was 20,988
    # findings in 3,140 of 4,172 documents, and `doc.prose.count(block)`
    # returned 1 for all of them.
    paragraph_counts: Counter[str] = Counter()
    for paragraph in doc.paragraphs:
        if len(paragraph.split()) >= min_words:
            paragraph_counts[re.sub(r"\s+", " ", paragraph).strip()] += 1

    sentence_counts: Counter[str] = Counter()
    for sentence in _SENTENCE_RE.findall(doc.prose):
        cleaned = re.sub(r"\s+", " ", sentence).strip()
        if len(cleaned.split()) >= min_words:
            sentence_counts[cleaned] += 1

    found = [(count, text) for text, count in paragraph_counts.items() if count > 1]
    found += [
        (count, text) for text, count in sentence_counts.items()
        # A sentence that IS a paragraph has already been judged as one; a
        # repeated paragraph's sentences repeat with it and are not news.
        if count > 1 and text not in paragraph_counts
    ]
    return found


# --------------------------------------------------------------------------
# The scan
# --------------------------------------------------------------------------
@dataclass
class DocumentArtifacts:
    document: str
    tier: str
    source: str
    resolved: bool
    artifacts: list[Artifact] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    duplicate_blocks: int = 0


def scan_document(path: Path, max_per_kind: int = 4) -> DocumentArtifacts:
    doc = load_cleaned(path)
    source = source_of(doc)
    text = doc.prose
    raw = resolve_raw(doc)
    result = DocumentArtifacts(doc.name, doc.tier, source, resolved=raw is not None)

    def add(kind: str, token: str, context: str, verdict: str = "extraction damage",
            note: str = "") -> None:
        result.counts[kind] += 1
        if sum(1 for a in result.artifacts if a.kind == kind) < max_per_kind:
            result.artifacts.append(
                Artifact(kind, doc.name, doc.tier, source, token, context, verdict, note)
            )

    # --- character-level damage, no source needed -------------------------
    for position, character in enumerate(text):
        if character == REPLACEMENT_CHAR:
            add("replacement_char", character, _context(text, position))
    for token, context in _finditer_contexts(_MOJIBAKE_RE, text):
        add("mojibake", token, context)
    for token, context in _finditer_contexts(_LIGATURE_RE, text):
        add("ligature", token, context)
    for token, context in _finditer_contexts(_HTML_ENTITY_RE, text):
        add("html_entity", token, context)
    for token, context in _finditer_contexts(_LEFTOVER_TAG_RE, text):
        add("leftover_markup", token, context)
    for token, context in _finditer_contexts(_WIKI_MARKUP_RE, text):
        add("leftover_markup", token, context)
    for token, context in _finditer_contexts(_DOUBLED_PUNCT_RE, text):
        add("doubled_punctuation", token, context)
    for token, context in _finditer_contexts(_EMPTY_BRACKET_RE, text):
        add("empty_bracket", token, context)
    for token, context in _finditer_contexts(_ORPHAN_BULLET_RE, text):
        add("orphan_bullet", token, context)
    for token, context in _finditer_contexts(_HYPHEN_BREAK_RE, text):
        add("hyphen_break", token, context)
    for token, context in _finditer_contexts(_URL_RE, text):
        add("url_fragment", token, context, verdict="review")

    if raw is None:
        for count, block in duplicate_blocks(doc):
            result.duplicate_blocks += 1
            result.counts["duplicate_block"] += 1
            if result.duplicate_blocks <= max_per_kind:
                result.artifacts.append(Artifact(
                    "duplicate_block", doc.name, doc.tier, source,
                    f"x{count}", block[:140], "review",
                    "repeated inside one document; no source to compare",
                ))
        return result

    from .fidelity import GENERATED_VOCABULARY
    generated = GENERATED_VOCABULARY.get(source, frozenset())

    view = raw_view(raw)
    raw_text = fold_quotes(view.all_text)
    # Two readings of the same bytes, FOR MARKUP SOURCES ONLY. The extractor
    # keeps inline tags glued, which is correct for "T<sub>max</sub>" -> "Tmax"
    # and wrong for "hyperthermic<span>isolated</span>" ->
    # "hyperthermicisolated"; the markup does not say which boundaries were
    # word breaks, so a token counts as known if either reading produces it.
    #
    # Not for JSON. There are no tags to strip, so the "spaced reading" is the
    # raw record text, and that put every camelCase field name - overallStatus,
    # healthyVolunteers, timeFrame - into the vocabulary, which made the
    # cleaner's own labels look like split words.
    if source in MARKUP_SOURCES:
        spaced_text = fold_quotes(
            re.sub(r"<[^>]+>", " ", raw.payload.decode("utf-8", "replace"))
        )
    else:
        spaced_text = raw_text
    raw_vocabulary = set(words(raw_text)) | set(words(spaced_text))
    # The source's own tokens, each squashed to its alphanumeric characters.
    # A SET, deliberately: membership means "the source has this token with
    # different punctuation", where a substring search would mean "these
    # characters occur somewhere", which any two adjacent words satisfy.
    # The unknown-token check reads alphanumerics, so the SOURCE side has
    # to be tokenised the same way. Comparing "anti-PD-1" against a
    # letters-only vocabulary made every trial name and antibody target in
    # the corpus look invented.
    raw_alnum = {token.lower()
                 for token in _UNKNOWN_TOKEN_RE.findall(raw_text)}
    raw_alnum |= {token.lower()
                  for token in _UNKNOWN_TOKEN_RE.findall(spaced_text)}
    squashed_tokens = {re.sub(r"[^a-z0-9]", "", token) for token in raw_alnum}
    squashed_tokens.discard("")

    # Paragraphs the document carried through essentially whole. A character
    # can only be called LOST from text that is actually here; a section the
    # word budget cut is missing, not stripped.
    from .fidelity import LOSS_COVERAGE_FLOOR, covered_paragraphs
    carried = covered_paragraphs(
        text, view.kept_paragraphs, floor=LOSS_COVERAGE_FLOOR
    )
    carried_text = "\n\n".join(view.kept_paragraphs[i] for i in carried)

    # A reference marker is damage only if the SOURCE does not write one. PDQ
    # and JATS both carry them and both cleaners remove them, so a survivor is
    # a miss; a trial record that genuinely prints "[18]" is not.
    for token, context in _finditer_contexts(_REFERENCE_MARKER_RE, text):
        add("reference_marker", token, context,
            verdict="extraction damage" if source in ("pdq", "europepmc") else "review")

    # --- tokens the source does not contain -------------------------------
    # Alphanumeric, because "KRYSTAL-1" and "anti-PD-1" are single
    # tokens and a letters-only pattern truncated both, then reported the
    # truncation it had just caused as damage.
    for token in sorted(set(_UNKNOWN_TOKEN_RE.findall(fold_quotes(text)))):
        # A suspended compound or a range leaves the hyphen on the token:
        # "OR-", "Cancer-", "inter-". That is the pattern's edge, not damage.
        token = token.strip("-" + chr(39) + "\u2019")
        if len(token) < 3:
            continue
        folded = fold_hyphens(token).lower()
        if folded in raw_vocabulary or folded in raw_alnum:
            continue
        # The cleaner's declared vocabulary is checked BEFORE shape
        # classification. Checked after, "Overall" - from the trials cleaner's
        # "Overall status:" line - was decomposed into "over" + "all" and
        # reported as a fusion defect.
        from .fidelity import GENERATED_VOCABULARY
        if folded in GENERATED_VOCABULARY.get(source, frozenset()):
            continue
        kind, note = classify_unknown(
            fold_hyphens(token), raw_vocabulary, squashed_tokens
        )
        at = text.find(token)
        if kind == "hyphenation_variant":
            verdict = "genuine source"
        elif kind == "unclassified":
            verdict = "review"
        else:
            verdict = "extraction damage"
        add(kind, token, _context(text, at if at >= 0 else 0),
            verdict=verdict, note=note)

    # A repetition is the CLEANER's only when the source does not repeat it.
    # An FDA label states its indications twice - Highlights and body - and a
    # PDQ summary repeats its survivorship advice; those are the source's.
    # Whitespace-normalised on both sides: the source's two copies of a
    # repeated section differ in line wrapping, so a byte comparison found one
    # and blamed the cleaner for the other.
    normalised_source = re.sub(r"\s+", " ", raw_text)
    normalised_spaced = re.sub(r"\s+", " ", spaced_text)
    for count, block in duplicate_blocks(doc):
        head = " ".join(block.split()[:12])
        source_copies = max(
            normalised_source.count(head), normalised_spaced.count(head)
        ) if head else 0
        if source_copies >= count:
            verdict, note = "genuine source", (
                f"repeated {count}x in the document, {source_copies}x in the source"
            )
        else:
            verdict, note = "extraction damage", (
                f"repeated {count}x in the document, {source_copies}x in the source"
            )
            result.duplicate_blocks += 1
            result.counts["duplicate_block"] += 1
        if verdict == "extraction damage" and result.duplicate_blocks <= max_per_kind:
            result.artifacts.append(Artifact(
                "duplicate_block", doc.name, doc.tier, source,
                f"x{count}", block[:140], verdict, note,
            ))

    for paragraph in doc.paragraphs:
        for pair, joined in split_word_candidates(
            paragraph, raw_vocabulary, generated
        ):
            at = text.find(pair)
            if at < 0:
                at = max(0, text.lower().find(pair.lower()))
            add("split_word", pair, _context(text, at),
                note=f"source has {joined!r}")

    # --- meaningful characters that did not survive -----------------------
    for character, name in MEANINGFUL_CHARS.items():
        in_carried = carried_text.count(character)
        in_clean = text.count(character)
        if in_carried > in_clean:
            at = carried_text.find(character)
            add("lost_character", f"{character} ({name})",
                _context(carried_text, at),
                note=f"{in_carried} in carried-through source text, "
                     f"{in_clean} in document")

    return result


def normalisation_is_lossless(text: str) -> tuple[bool, list[str]]:
    """Invariant 2's proof obligation, for the one fold this project applies.

    Only U+2010/U+2011 (hyphens identical in appearance to ASCII) and U+00AD
    (a zero-width line-break hint) are folded. Everything NFKC would also
    change - superscripts, micro sign, ligature glyphs, the relational
    operators - is listed as a difference, which is why NFKC is not used.
    """
    folded = fold_hyphens(text)
    nfkc = unicodedata.normalize("NFKC", text)
    differences: list[str] = []
    for index, character in enumerate(text):
        if index < len(nfkc) and nfkc[index] != character:
            differences.append(f"NFKC would change {character!r} at {index}")
        if len(differences) >= 20:
            break
    # The fold must change nothing except the three declared characters.
    for character in set(text) - set(folded):
        if character not in ("‐", "‑", "­"):
            differences.append(f"fold removed undeclared {character!r}")
    return (not differences), differences
