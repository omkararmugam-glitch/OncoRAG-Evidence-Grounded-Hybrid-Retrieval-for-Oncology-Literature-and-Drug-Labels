"""
Part 4: a deterministic post-generation verifier - the anti-hallucination layer.

WHAT THIS IS, AND WHAT IT IS NOT
--------------------------------
This runs in CODE, after generation, on every answer, before it is returned.
It takes the answer text and the numbered context blocks the model was given,
and asks whether each sentence's content can be found in the blocks that
sentence cites.

It is a HEURISTIC. It cannot tell whether a claim is true, only whether the
cited passage contains the same numbers, names and quoted words. A sentence
can pass every check here and still be wrong, and a correct sentence can fail
because it paraphrases. That is stated plainly rather than buried, and the
calibration numbers in evaluation/results/ are the measurement of how often
each happens.

WHY A VERIFIER AND NOT A BETTER PROMPT. The prompt already forbids
uncited claims, and the project has measured how often the model obeys it. The
verifier exists because prompt compliance is a tendency and a code check is a
guarantee: the one thing a reader of a clinical answer cannot do is tell, from
the prose, which sentences were grounded.

THE CHECKS, in the order a failure matters:

  numeric   every number, percentage, dose, hazard ratio, p-value and year in
            a sentence must appear in a chunk that sentence cites, IN THE SAME
            FORM. "0.29" does not satisfy "0.92", and "50 Gy" does not satisfy
            "50 mg".
  entity    every drug, gene or biomarker symbol, cancer type and stage must
            appear in a cited chunk. Gene symbols are compared
            case-sensitively, because HER2 and her2 are not the same claim and
            `Brca1` is not a symbol anyone writes.
  quote     anything inside quotation marks must be a verbatim substring of a
            cited chunk.
  support   the sentence's claim must be supported by the chunk it cites,
            judged by content-word overlap and, when available, a locally run
            entailment cross-encoder. No LLM quota is used.
  scope     a sentence asserting a different value of a factor the question
            named - HER2-negative under a HER2-positive question, Stage III
            under Stage II - is a failure, not a near miss.
  leakage   the answer must never contain a corpus folder name
            (`wikipedia_general`, `patient_facing`, `clinical_reference`) or an
            internal prompt rule name. Those are implementation details, and a
            reader seeing them learns nothing and distrusts everything.

An "entity appears only in a NON-cited chunk" is reported separately from
"appears nowhere", because the two have different causes: the first is a
citation pointing at the wrong block, the second is the model supplying the
name itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .context_builder import ContextBlock
from .oncology_drugs import ALL_DRUGS

# --------------------------------------------------------------------------
# What counts as a checkable token
# --------------------------------------------------------------------------
# Numbers that carry meaning. A bare "2" in "Figure 2" is noise; a dose, a
# percentage, a hazard ratio, a p-value and a year are what an answer turns on.
# LONGEST FIRST. Every compound unit must appear before its own prefix, or
# the alternation stops early: with `mg` ahead of `mg/mL` the extractor
# turned "10 mg/mL" into "10 mg", and the matcher then refused to find it
# inside "10 mg/mL" - by the same guard that correctly stops
# "8 mg" matching "8 mg/kg". The extractor and the matcher have to
# agree about where a unit ends, and this ordering is how.
_UNIT = (
    r"mg/m2|mg/m²|mg/kg|mg/mL|mg/ml|mg/dL|mg/dl|mcg/kg|mcg/mL|"
    r"µg/mL|ug/mL|units?/mL|IU/mL|mmol/L|mEq/L|"
    r"mg|mcg|µg|ug|ng|g|kg|mL|ml|L|"
    r"Gy|cGy|IU|mmol|mol|nM|µM|uM|mm|cm|"
    r"months?|weeks?|days?|years?|cycles?|fractions?|hours?"
)
_QUANTITY_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*%"
    r"|[pP]\s*[<>=≤≥]{1,2}\s*0?\.\d+"
    r"|\d+(?:\.\d+)?\s*(?:[-‐-―−]|to)\s*\d+(?:\.\d+)?"
    # A RATIO OF TWO QUANTITIES is one token: "30 mg/3 mL" is a strength,
    # not a 30 mg dose. Captured whole so the matcher sees what the source wrote.
    rf"|\d+(?:\.\d+)?\s*(?:{_UNIT})\s*/\s*\d+(?:\.\d+)?\s*(?:{_UNIT})\b"
    rf"|\d+(?:\.\d+)?\s*(?:{_UNIT})\b"
    r"|\b(?:19|20)\d{2}\b"
    r"|\d+\.\d+"
)

# A gene, biomarker or variant symbol: letters-then-digits, or a short all-caps
# run. Compared case-sensitively.
_SYMBOL_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z]*\d+[A-Za-z\d]*|[A-Z]{2,6}(?:-[A-Z0-9]{1,4})?)\b"
)

# Stage and TNM expressions.
_STAGE_RE = re.compile(
    r"\bstage\s+(?:0|I{1,3}V?|IV|[0-4])(?:[A-C])?\b"
    r"|\b[TN][0-4][a-c]?(?:[NM][0-3][a-c]?)+\b",
    re.IGNORECASE,
)

_QUOTE_RE = re.compile(r"[“\"]([^”\"]{12,400})[”\"]")

# Folder names and internal rule names that must never reach a reader.
TIER_FOLDER_NAMES: tuple[str, ...] = (
    "wikipedia_general", "patient_facing", "clinical_reference",
    "clinical_trials", "research_literature", "general_medical_v1", "legal_v1",
)
TIER_DISPLAY_LABELS: dict[str, str] = {
    "wikipedia_general": "general reference",
    "patient_facing": "patient-facing summary",
    "clinical_reference": "clinical reference",
    "clinical_trials": "trial registry record",
    "research_literature": "research article",
}
# Names of rules that live in the prompt. A reader must not be told that an
# answer follows "the factor-value rule"; they should be told what the answer
# does, in words that mean something without the prompt in front of them.
# NAMES, not fragments. `per the factor` and `per the rule` were on this list
# and fired on "per the factor status, dosing differs" and "per the rule of
# thirds" - ordinary clinical phrasing. A leakage rate inflated by those would
# have reported this defect as unfixed after it was fixed, and the audit would
# have drawn the opposite conclusion from its own measurement.
#
# A model only writes "the factor-value rule" if it is repeating a rule it was
# handed, so the specific names are the signal. "as instructed above" stays
# because it refers the reader to instructions they cannot see.
INTERNAL_RULE_NAMES: tuple[str, ...] = (
    "factor-value rule", "factor value rule", "tier rule", "tier-rule",
    "grounding rule", "closing-line rule", "closing line rule",
    "single-section prompt", "GROUNDED_SYSTEM_PROMPT", "system prompt",
    "as instructed above", "as the rule requires", "the rule above",
)

# Symbols that are English words or formatting, not biomarkers. Without this
# the entity check fires on every sentence.
_SYMBOL_STOPWORDS = frozenset({
    "I", "II", "III", "IV", "A", "AND", "OR", "THE", "NOT", "FOR", "WITH",
    "CT", "MRI", "PET", "US", "FDA", "NCI", "PDQ", "WHO", "ECOG", "OS", "PFS",
    "DFS", "ORR", "CR", "PR", "SD", "PD", "AE", "SAE", "QOL", "IV", "IM", "PO",
    "BID", "TID", "QD", "ULN", "LLN", "CI", "HR", "RR", "OR",
})

# Section headings whose content must introduce nothing new. These are the
# hypothetical-scenario sections, and part (g) measures them separately.
# A SOURCE INVENTORY: a sentence whose subject is the corpus rather than the
# disease. "The retrieved sources cover X", "the documents describe Y", "the
# documentation does not contain Z".
#
# These name other cancer types and stages on purpose - that is how an honest
# refusal tells a reader the corpus holds something else - so the scope check
# must not read them as claims about the asked-for condition. Narrow by
# design: the test is the sentence's SUBJECT, not whether it sounds like
# meta-commentary, because a broad rule here would excuse real violations.
SOURCE_INVENTORY_RE = re.compile(
    r"\b(?:the\s+)?(?:retrieved\s+)?(?:sources?|documents?|documentation|"
    r"passages?|excerpts?|records?|search results?)\b[^.]{0,60}?\b"
    r"(?:cover|covers|covered|describe|describes|address|addresses|include|"
    r"includes|mention|mentions|contain|contains|discuss|discusses|list|"
    r"lists|relate|relates|focus|focuses|provide|provides|do not|does not|"
    r"did not|lack|lacks)\b",
    re.IGNORECASE,
)


# The answer's bibliography. Everything under it is a reference label.
SOURCES_SECTION_RE = re.compile(r"^\s*#{0,4}\s*sources\b", re.IGNORECASE)

EXAMPLE_SECTION_RE = re.compile(
    r"^\s*#{0,4}\s*(?:practical\s+example|worked\s+example|example\s+scenario"
    r"|putting\s+it\s+together)\b",
    re.IGNORECASE,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z“\"(])")
_CITATION_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]*[A-Za-z]|[A-Za-z]")

# Content words carry the claim; function words are shared by every sentence
# in the language and would make any two look similar.
_STOPWORDS = frozenset(
    "a an the and or but if then than that this these those of in on at to "
    "for with without from by as is are was were be been being has have had "
    "do does did can could may might must should would will shall not no nor "
    "it its they them their there here when which who whom whose while also "
    "more most less least other such same both each any all some into over "
    "under about between during per using used use may".split()
)


def content_words(text: str) -> set[str]:
    return {
        word.lower() for word in _WORD_RE.findall(text)
        if word.lower() not in _STOPWORDS and len(word) > 2
    }


def quantities(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", m.group(0).strip())
            for m in _QUANTITY_RE.finditer(text)]


def symbols(text: str) -> list[str]:
    return [m.group(0) for m in _SYMBOL_RE.finditer(text)
            if m.group(0) not in _SYMBOL_STOPWORDS]


def drugs_in(text: str) -> list[str]:
    lowered = text.lower()
    return [drug for drug in ALL_DRUGS
            if re.search(rf"\b{re.escape(drug.lower())}\b", lowered)]


def stages_in(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", m.group(0)).strip() for m in _STAGE_RE.finditer(text)]


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------
@dataclass
class Finding:
    """One thing the verifier could not confirm."""

    check: str
    sentence: str
    token: str
    detail: str
    section: str = ""
    cited: tuple[int, ...] = ()
    # `unsupported` - the token is in no cited block, and no block at all.
    # `miscited`    - it IS in the context, but not in the blocks cited here.
    # `unverified`  - the support heuristic could not confirm the sentence.
    severity: str = "unsupported"


@dataclass
class Sentence:
    text: str
    citations: tuple[int, ...]
    section: str
    in_example: bool
    # A line in the answer's Sources list. It is a document title in a
    # reference list, not an assertion, so the claim checks do not apply to
    # it - applying them reported "the answer asserts Non-Hodgkin Lymphoma"
    # about a bibliography entry.
    in_sources: bool = False


@dataclass
class VerificationReport:
    sentences: int = 0
    cited_sentences: int = 0
    findings: list[Finding] = field(default_factory=list)
    support_scores: list[float] = field(default_factory=list)
    example_sentences: int = 0
    example_findings: int = 0
    # Document titles in the Sources list naming a different value of a factor
    # the question named. NOT a wrong claim - it means retrieval returned
    # off-target documents, which is worth knowing under its own name.
    off_topic_sources: int = 0
    checks_run: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return not self.blocking

    @property
    def blocking(self) -> list[Finding]:
        """Findings that stop an answer being returned as written.

        `unverified` is excluded: the support heuristic is the least reliable
        check here, and withholding an answer on its word alone would mean
        suppressing correct paraphrases. It is reported, not enforced.
        """
        return [f for f in self.findings if f.severity in ("unsupported", "miscited")]

    @property
    def unsupported_sentences(self) -> int:
        return len({f.sentence for f in self.blocking})

    def summary(self) -> dict:
        by_check: dict[str, int] = {}
        for finding in self.findings:
            by_check[finding.check] = by_check.get(finding.check, 0) + 1
        return {
            "sentences": self.sentences,
            "cited_sentences": self.cited_sentences,
            "findings": len(self.findings),
            "blocking": len(self.blocking),
            "unsupported_sentences": self.unsupported_sentences,
            "by_check": by_check,
            "example_sentences": self.example_sentences,
            "example_findings": self.example_findings,
            "off_topic_sources": self.off_topic_sources,
            "support_min": min(self.support_scores) if self.support_scores else None,
            "support_mean": (
                sum(self.support_scores) / len(self.support_scores)
                if self.support_scores else None
            ),
        }


# --------------------------------------------------------------------------
# Splitting the answer
# --------------------------------------------------------------------------
def split_sentences(answer: str) -> list[Sentence]:
    """Sentences, each tagged with the citations it carries and its section.

    Headings are not sentences and are skipped, but they set the section for
    everything beneath them - which is what lets the scope check know that a
    paragraph sits under "HER2-positive" and the example check know where the
    worked example starts.
    """
    out: list[Sentence] = []
    section = ""
    in_example = False
    in_sources = False
    for line in answer.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#") or (
            stripped.startswith("**") and stripped.endswith("**") and len(stripped) < 90
        ):
            heading = stripped.strip("#* ").strip()
            # A bold tier label inside the Sources list is a sub-heading of
            # it, not a new section, so the flag has to survive it.
            if SOURCES_SECTION_RE.match(stripped):
                in_sources = True
            elif stripped.startswith("#"):
                in_sources = False
            section = heading
            in_example = bool(EXAMPLE_SECTION_RE.match(stripped))
            continue
        body = re.sub(r"^\s*[-*•]\s*", "", stripped)
        for piece in _SENTENCE_SPLIT_RE.split(body):
            text = piece.strip()
            if len(text) < 12:
                continue
            numbers: list[int] = []
            for match in _CITATION_RE.finditer(text):
                numbers.extend(
                    int(part) for part in re.split(r"\s*,\s*", match.group(1))
                )
            out.append(Sentence(
                text, tuple(sorted(set(numbers))), section, in_example,
                in_sources=in_sources,
            ))
    return out


# --------------------------------------------------------------------------
# The verifier
# --------------------------------------------------------------------------
def verify_answer(
    answer: str,
    blocks: list[ContextBlock],
    question: str = "",
    support_floor: float = 0.28,
) -> VerificationReport:
    """Check an answer against the blocks it was generated from.

    `support_floor` is the content-word overlap below which a sentence is
    recorded as `unverified`. It is calibrated against hand-labelled sentences
    in scripts/calibrate_verifier.py rather than chosen; the default here is
    the calibrated value.
    """
    report = VerificationReport(
        checks_run=("numeric", "entity", "quote", "support", "scope", "leakage")
    )
    by_number = {block.number: block for block in blocks}
    all_text = "\n".join(
        f"{block.title}\n{block.section}\n{block.text}" for block in blocks
    )

    # (f) Leakage is a property of the whole answer, not of one sentence.
    for folder in TIER_FOLDER_NAMES:
        if re.search(rf"\b{re.escape(folder)}\b", answer):
            report.findings.append(Finding(
                "leakage", "", folder,
                f"corpus folder name in answer text; display label is "
                f"{TIER_DISPLAY_LABELS.get(folder, folder)!r}",
                severity="unsupported",
            ))
    for name in INTERNAL_RULE_NAMES:
        if re.search(rf"\b{re.escape(name)}\b", answer, re.IGNORECASE):
            report.findings.append(Finding(
                "leakage", "", name,
                "internal prompt rule named in answer text",
                severity="unsupported",
            ))

    sentences = split_sentences(answer)
    report.sentences = len(sentences)
    report.cited_sentences = sum(1 for s in sentences if s.citations)

    # (e) The factor values the question itself named, for the scope check.
    question_factors = _factor_values(question)

    for sentence in sentences:
        if sentence.in_sources:
            # Not a claim. Only the off-topic-source count applies, and that
            # is a statement about RETRIEVAL rather than about the answer.
            for kind, wanted in question_factors.items():
                for value in _factor_values(sentence.text).get(kind, set()):
                    if value not in wanted:
                        report.off_topic_sources += 1
            continue
        if sentence.in_example:
            report.example_sentences += 1
        before = len(report.findings)

        # TITLE AND SECTION INCLUDED. A citation points at a BLOCK, and
        # the model is shown each one as "SOURCE: <title> /
        # SECTION: <section> / CONTENT: <text>". Comparing against
        # the body alone reported a drug named in the title - cited
        # correctly, and visible to the model - as miscited.
        cited_text = "\n".join(
            f"{by_number[number].title}\n{by_number[number].section}\n"
            f"{by_number[number].text}"
            for number in sentence.citations if number in by_number
        )

        # (a) numeric
        for token in quantities(sentence.text):
            if _token_present(token, cited_text):
                continue
            severity = "miscited" if _token_present(token, all_text) else "unsupported"
            report.findings.append(Finding(
                "numeric", sentence.text, token,
                "not in the cited blocks" if severity == "miscited"
                else "not in any retrieved block",
                sentence.section, sentence.citations, severity,
            ))

        # (b) entity
        for token in set(drugs_in(sentence.text)):
            if re.search(rf"\b{re.escape(token)}\b", cited_text, re.IGNORECASE):
                continue
            severity = ("miscited"
                        if re.search(rf"\b{re.escape(token)}\b", all_text, re.IGNORECASE)
                        else "unsupported")
            report.findings.append(Finding(
                "entity", sentence.text, token, "drug name",
                sentence.section, sentence.citations, severity,
            ))
        for token in set(symbols(sentence.text)):
            # Case-sensitive: HER2 and her2 are not the same claim.
            if token in cited_text:
                continue
            severity = "miscited" if token in all_text else "unsupported"
            report.findings.append(Finding(
                "entity", sentence.text, token, "gene or biomarker symbol",
                sentence.section, sentence.citations, severity,
            ))
        for token in set(stages_in(sentence.text)):
            if re.search(re.escape(token), cited_text, re.IGNORECASE):
                continue
            severity = ("miscited"
                        if re.search(re.escape(token), all_text, re.IGNORECASE)
                        else "unsupported")
            report.findings.append(Finding(
                "entity", sentence.text, token, "stage",
                sentence.section, sentence.citations, severity,
            ))

        # (c) quote
        for match in _QUOTE_RE.finditer(sentence.text):
            quoted = re.sub(r"\s+", " ", match.group(1)).strip()
            haystack = re.sub(r"\s+", " ", cited_text)
            if quoted not in haystack:
                report.findings.append(Finding(
                    "quote", sentence.text, quoted[:80],
                    "quoted text is not a verbatim substring of a cited block",
                    sentence.section, sentence.citations, "unsupported",
                ))

        # (d) support
        if sentence.citations and cited_text:
            score = support_score(sentence.text, cited_text)
            report.support_scores.append(score)
            if score < support_floor:
                report.findings.append(Finding(
                    "support", sentence.text, f"{score:.2f}",
                    f"content-word overlap below {support_floor:.2f}",
                    sentence.section, sentence.citations, "unverified",
                ))

        # (e) scope. A sentence inventorying the corpus is excluded for the
        # reason SOURCE_INVENTORY_RE documents: naming another condition
        # there is how a refusal explains itself.
        inventory = bool(SOURCE_INVENTORY_RE.search(sentence.text))
        for kind, wanted in question_factors.items():
            for value in _factor_values(sentence.text).get(kind, set()):
                if value in wanted:
                    continue
                if inventory:
                    report.off_topic_sources += 1
                    continue
                report.findings.append(Finding(
                    "scope", sentence.text, value,
                    f"question asked about {sorted(wanted)} for {kind}",
                    sentence.section, sentence.citations, "unsupported",
                ))

        if sentence.in_example and len(report.findings) > before:
            report.example_findings += len(report.findings) - before

    return report


def support_score(sentence: str, cited_text: str) -> float:
    """Share of the sentence's content words present in the cited text.

    Deliberately the simplest thing that works, and reported as a number
    rather than a verdict. A paraphrase scores low while being correct, which
    is why a low score is recorded as `unverified` and never blocks an answer
    on its own.
    """
    sentence_words = content_words(sentence)
    if not sentence_words:
        return 1.0
    cited_words = content_words(cited_text)
    return len(sentence_words & cited_words) / len(sentence_words)


def _quantity_pattern(token: str) -> str:
    """A regex for a quantity, accepting any spacing a reader would accept.

    The token is compacted first, so "8 mg/kg" and "8mg/kg" produce the SAME
    pattern and match each other in both directions. Whitespace is then
    allowed only where a reader would tolerate it - between a digit and a
    letter, and around a slash or a dash - rather than between every pair of
    characters, which would let "0.5 4" satisfy "0.54".
    """
    compact = re.sub(r"\s+", "", token)
    parts: list[str] = []
    for index, character in enumerate(compact):
        parts.append(re.escape(character))
        if index + 1 >= len(compact):
            continue
        following = compact[index + 1]
        boundary = (
            character.isdigit() != following.isdigit()
            or character in "/-"
            or following in "/-"
        )
        if boundary:
            parts.append(r"\s*")
    return "".join(parts)


def _token_present(token: str, haystack: str) -> bool:
    """Is this quantity in the text, in the same form?

    Spacing is flexible both ways - "50 mg" and "50mg" are the same claim -
    but the VALUE is not, in either direction:

      * "0.29" must not be satisfied by "0.292" or by "29";
      * "8 mg" must not be satisfied by "8 mg/kg", which is a different dose
        by a factor of body weight. The trailing guard rejects a following
        digit, letter or slash, because each of those means the source's
        quantity continues past where the answer's stopped.
    """
    if not haystack:
        return False
    pattern = _quantity_pattern(token)
    return re.search(
        rf"(?<![\d.]){pattern}(?![\d]|[A-Za-z]|\s*/)", haystack
    ) is not None


def _factor_values(text: str) -> dict[str, set[str]]:
    """Factor values named in a piece of text, via the project's own extractor.

    Reused rather than re-implemented so the verifier and the retrieval path
    cannot disagree about what "HER2-positive" is.
    """
    from .clinical_factors import extract_factors

    found: dict[str, set[str]] = {}
    for factor in extract_factors(text):
        found.setdefault(factor.kind, set()).add(factor.label)
    return found


# --------------------------------------------------------------------------
# What to do about a failure
# --------------------------------------------------------------------------
WITHHELD_NOTICE = (
    "This answer could not be verified against the source documents, so the "
    "generated text has been withheld. The retrieved passages are shown below "
    "with their citations, so the documents can be read directly. This is not "
    "medical advice."
)


def regeneration_note(report: VerificationReport, limit: int = 8) -> str:
    """The list of unsupported claims, for one regeneration attempt.

    Phrased as the specific tokens that could not be found, because "be more
    careful" is not actionable and a model given a vague instruction tends to
    drop content rather than ground it.
    """
    lines = [
        "The previous draft contained statements that could not be found in "
        "the numbered sources. Rewrite the answer using only what the sources "
        "state, and cite the block that supports each statement.",
        "",
        "Specifically, these could not be found in the blocks cited for them:",
    ]
    for finding in report.blocking[:limit]:
        where = (f"[{', '.join(str(n) for n in finding.cited)}]"
                 if finding.cited else "no citation")
        lines.append(f"- {finding.token!r} ({finding.check}, cited {where})")
    if len(report.blocking) > limit:
        lines.append(f"- and {len(report.blocking) - limit} more")
    return "\n".join(lines)
