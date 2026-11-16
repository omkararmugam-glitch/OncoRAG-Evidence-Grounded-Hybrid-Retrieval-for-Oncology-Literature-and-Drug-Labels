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
# THE EXTRACTOR AND THE MATCHER MUST AGREE ABOUT WHERE A QUANTITY ENDS.
# The matcher refuses "8 mg" against "8 mg/kg" (a different dose) because the
# source's unit continues past where the answer's token stopped. That guard is
# right, and it means the extractor has to capture the WHOLE unit: when it
# stopped early, a correct answer was refused by its own source. The first
# version fixed this by listing compound units one at a time (mg/mL, mg/kg,
# mg/m2/day ...), and every unit not on the list failed the same way: g/L,
# IU/L, mg/day, mg/kg/dose, mg/m^2, "mg/m 2" (the label's superscript with its
# stray space). So the unit is now a base unit followed by any chain of
# "/word" segments, where "m" may carry an area exponent in any of its forms.
#
# A NUMBER MAY CARRY THOUSANDS SEPARATORS. "1,000 mg/m2" was extracted from its
# second half, as "000 mg/m2". That made a correct answer fail - and made a
# WRONG one pass, because "000 mg" is present inside "2,000 mg".
_NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_UNIT_BASE = (
    r"mcg|mg|µg|ug|ng|kg|mEq|mmol|mol|mL|ml|dL|dl|cGy|Gy|IU|U(?=/)|nM|µM|uM|"
    r"mm|cm|g|L|units?"
)
_UNIT_WORD = r"months?|weeks?|days?|years?|cycles?|fractions?|hours?"
_UNIT_SUFFIX = r"(?:/(?:m(?:\s?\^?[2²](?:bsa)?)?|[A-Za-z]+))*"
_UNIT = rf"(?:{_UNIT_BASE}){_UNIT_SUFFIX}"
_QUANTITY_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*%"
    r"|[pP]\s*[<>=≤≥]{1,2}\s*0?\.\d+"
    r"|\d+(?:\.\d+)?\s*(?:[-‐-―−]|to)\s*\d+(?:\.\d+)?"
    # A RATIO OF TWO QUANTITIES is one token: "30 mg/3 mL" is a strength,
    # not a 30 mg dose. Captured whole so the matcher sees what the source wrote.
    rf"|{_NUM}\s*{_UNIT}\s*/\s*{_NUM}\s*{_UNIT}\b"
    rf"|{_NUM}\s*(?:{_UNIT}|{_UNIT_WORD})\b"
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


# AN ABSENCE CLAIM: "the documentation does not state a 12 Gy dose". The
# number in it is the thing being DENIED, so "the number must appear in a
# cited block" is exactly backwards for it - a correct denial fails that
# check by being correct. 19 of the 27 numeric false positives in the
# labelled set were this.
#
# Narrow on purpose: a corpus noun as subject, then a negated reporting verb.
# "Patients did not respond" is a claim about medicine and is NOT a denial.
_CORPUS_NOUN = (
    r"(?:documentation|documents?|sources?|records?|text|labels?|summar(?:y|ies)|"
    r"passages?|materials?|literature|excerpts?)"
)
DENIAL_RE = re.compile(
    # A period inside a number ("RECIST 1.1") is not a sentence boundary.
    rf"\b{_CORPUS_NOUN}\b(?:[^.;]|\.(?=\d)){{0,200}}?"
    r"\b(?:do|does|did)\s+not\s+(?:state|contain|mention|list|address|include|"
    r"specify|report|provide|support)\b",
    re.IGNORECASE,
)

# The answer's own templated scope note. It is the system speaking about what
# it left out, not a claim a block could support (labels F53, F57, F58).
SCOPE_NOTE_RE = re.compile(r"\bthat content does not apply to\b", re.IGNORECASE)

# Units that are English words. "18 years" and the registry's "18 Years" are
# the same age (label F16). Symbols stay case-sensitive: mg is not Mg.
_WORD_UNIT_RE = re.compile(
    r"(?:months?|weeks?|days?|years?|cycles?|fractions?|hours?)$", re.IGNORECASE)

_RATE_SUFFIX_RE = re.compile(r"\s*/\s*(?:day|dose)$", re.IGNORECASE)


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
        checks_run=("numeric", "entity", "quote", "support", "scope", "leakage",
                    "denial")
    )
    on_subject = subject_blocks(question, blocks)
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

        # (0) An absence claim is verified by ABSENCE. Each denied value is
        # looked for in the blocks about the question's subject and in the
        # blocks the sentence cites. Found there, the denial is contradicted
        # and fails. Found nowhere there, it holds, and only then are those
        # values excused from "must appear in a cited block".
        is_denial = bool(DENIAL_RE.search(sentence.text))
        is_scope_note = bool(SCOPE_NOTE_RE.search(sentence.text))
        excused: set[str] = set()
        if is_denial:
            checked = {block.number: block for block in on_subject}
            for number in sentence.citations:
                if number in by_number:
                    checked[number] = by_number[number]
            for token in denied_quantities(sentence.text):
                holder = next(
                    (number for number, block in sorted(checked.items())
                     if _quantity_supported(
                         token, f"{block.title}\n{block.section}\n{block.text}")),
                    None)
                if holder is None:
                    excused.add(token)
                else:
                    report.findings.append(Finding(
                        "denial", sentence.text, token,
                        f"the answer denies this value, but block [{holder}] "
                        "contains it",
                        sentence.section, sentence.citations, "unsupported",
                    ))
                    excused.add(token)   # reported once, as a denial

        # An uncited sentence that introduces cited items ("...the following:")
        # or denies something cites no block, so a name in it cannot be
        # "cited to the wrong block" (labels F01, F04-F07, F15, F49, F52).
        # A name found NOWHERE in the context is still reported.
        uncited_frame = not sentence.citations and (
            is_denial or sentence.text.rstrip().endswith(":"))
        forgive_miscited = uncited_frame or is_scope_note

        # (a) numeric
        for token in quantities(sentence.text):
            if token in excused:
                continue
            if _quantity_supported(token, cited_text):
                continue
            severity = "miscited" if _quantity_supported(token, all_text) else "unsupported"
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
            if severity == "miscited" and forgive_miscited:
                continue
            report.findings.append(Finding(
                "entity", sentence.text, token, "drug name",
                sentence.section, sentence.citations, severity,
            ))
        for token in set(symbols(sentence.text)):
            # Case-sensitive: HER2 and her2 are not the same claim.
            if token in cited_text:
                continue
            severity = "miscited" if token in all_text else "unsupported"
            if severity == "miscited" and forgive_miscited:
                continue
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
            if severity == "miscited" and forgive_miscited:
                continue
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
        if sentence.citations and cited_text and not (is_denial or is_scope_note):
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
        for kind, value, wanted in scope_conflicts(question, sentence.text):
            if inventory:
                report.off_topic_sources += 1
                continue
            report.findings.append(Finding(
                "scope", sentence.text, value,
                f"question asked about {wanted} for {kind}",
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
            # Sources write "p = 0.01"; the compact form is "p=0.01".
            or character in "<>=≤≥"
            or following in "<>=≤≥"
        )
        if boundary:
            parts.append(r"\s*")
    return "".join(parts)


_DASH_VARIANTS = str.maketrans({c: "-" for c in "‐‑‒–—−"})


def fold_dashes(text: str) -> str:
    """Hyphen, en dash, em dash, figure dash, non-breaking hyphen and the minus
    sign compare as one character. COMPARISON ONLY: the stored text and the
    answer keep the characters their source used. `18–75` and `18-75` are the
    same range; `18-57` is not (the digits are untouched), and a minus sign stays
    a sign (`−5` becomes `-5`, which still does not match a bare `5`)."""
    return text.translate(_DASH_VARIANTS)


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
    token, haystack = fold_dashes(token), fold_dashes(haystack)
    pattern = _quantity_pattern(token)
    # Word units ("18 Years") and the letter of a p-value ("P = 0.916") are
    # capitalised either way in sources. Symbols (mg, Gy) stay case-sensitive.
    flags = re.IGNORECASE if (_WORD_UNIT_RE.search(token)
                              or re.match(r"[pP]\s*[<>=≤≥]", token)) else 0
    # An area unit is followed by a letter in the stored text when the source's
    # superscript was flattened ("mg/m 2orally", "mg/m 2or"), so a letter
    # directly after "m2" is the extraction defect and not a longer unit.
    # Nothing else may be followed by a letter.
    letters = "" if re.search(r"m\s?\^?[2²]$", token) else "|[A-Za-z]"
    return re.search(
        # The LEADING guard treats "1," as part of the number as well as a
        # digit or a point: "250 mg" must not be found inside "1,250 mg".
        rf"(?<![\d.])(?<!\d,){pattern}(?![\d]{letters}|\s*/)", haystack, flags
    ) is not None


def _quantity_supported(token: str, haystack: str) -> bool:
    """`_token_present`, plus the one fallback that keeps the rate units safe.

    Adding "mg/m2/day" to the unit list makes the answer's token longer. If
    the source wrote "45 mg/m2 daily", the longer token would now miss where
    the shorter one used to match - a new false positive made by a fix. So a
    per-day token that is not found is retried without its "/day", under the
    old rule. This can only remove a finding the old verifier did not raise.
    """
    if _token_present(token, haystack):
        return True
    shorter = _RATE_SUFFIX_RE.sub("", token)
    return shorter != token and _token_present(shorter, haystack)


def subject_blocks(question: str, blocks: list[ContextBlock]) -> list[ContextBlock]:
    """The retrieved blocks that are ABOUT what the question names.

    A denial is checked against these, not against everything retrieved: "the
    sorafenib label does not state 600 mg" is true even when a block about a
    different drug, pulled in by the number, does say 600 mg. A block is about
    the question's subject when its title names a drug the question names, or
    when most of its title's words are in the question (the suite's questions
    quote document titles). If nothing qualifies, EVERY block is used: with no
    way to tell which blocks are on-subject, the strict reading is the safe one.
    """
    drugs = drugs_in(question)
    question_words = content_words(question)
    chosen: list[ContextBlock] = []
    for block in blocks:
        title = block.title or ""
        if drugs and any(re.search(rf"\b{re.escape(d)}\b", title, re.IGNORECASE)
                         for d in drugs):
            chosen.append(block)
            continue
        title_words = content_words(title)
        if title_words and len(title_words & question_words) / len(title_words) >= 0.6:
            chosen.append(block)
    return chosen or list(blocks)


def denied_quantities(sentence: str) -> list[str]:
    """Quantities a denial sentence denies: the ones AFTER the negation.

    "The record lists 5 mg but does not contain 10 mg" asserts 5 mg and denies
    10 mg. Only the second is exempt from the ordinary numeric check.
    """
    match = DENIAL_RE.search(sentence)
    if not match:
        return []
    return quantities(sentence[match.end():])


def _stage_parts(label: str) -> tuple[str, str] | None:
    """('III', 'A') for "Stage IIIA"; the base alone for the two named stages."""
    if label == "Metastatic Disease":
        return "IV", ""
    if label == "Carcinoma In Situ":
        return "0", ""
    match = re.match(r"Stage (0|IV|I{1,3})([ABC]?)$", label)
    return (match.group(1), match.group(2)) if match else None


def scope_conflicts(question: str, sentence: str) -> list[tuple[str, str, list[str]]]:
    """Factor values in `sentence` that conflict with what the question named.

    Returns (kind, value, wanted). The old rule was set difference: any value
    of a kind the question named, other than the exact label asked for, was a
    violation. 20 of its 22 findings in the labelled set were wrong, for four
    reasons this version handles and no others:

      * STAGES ARE A HIERARCHY. IIIA, IIIB and IIIC are stage III, so they
        satisfy a question about stage III. The reverse does not hold: a
        question naming IIIA is not answered by IIIB.
      * "Metastatic" and stage IV are one value.
      * A sentence that ALSO names the asked value ("stage III or stage IV",
        "HER2-negative, hormone receptor-positive") is not off-question.
      * A marker named with no status ("the EGFR gene") states no value, so
        it cannot be a different one. ER-positive is hormone-receptor-positive.

    Other kinds (cancer type, treatment history) keep the old rule: no
    labelled false positive involved them.
    """
    from .clinical_factors import extract_factors, stages_named

    asked: dict[str, list] = {}
    for factor in extract_factors(question):
        asked.setdefault(factor.kind, []).append(factor)
    if not asked:
        return []

    in_sentence = extract_factors(sentence)
    sentence_labels = {factor.label for factor in in_sentence}
    # EXPLICIT stage mentions only, for the range test. `stages_named` counts
    # any word beginning "metasta" as stage IV, so "distant metastasis-free
    # survival" in a sentence about a stage III study made that sentence look
    # like it named stage IV. On the held-out set that released two real
    # findings (stage III and stage I-III study data offered under a stage IV
    # question), so that part of the fix was reverted: a range includes the
    # asked stage only when the stage is written out.
    explicit = re.sub(r"metasta\w*|in[- ]situ|DCIS", " ", sentence,
                      flags=re.IGNORECASE)
    conflicts: list[tuple[str, str, list[str]]] = []
    seen: set[tuple[str, str]] = set()

    for factor in in_sentence:
        wanted = asked.get(factor.kind)
        if not wanted:
            continue
        wanted_labels = sorted({w.label for w in wanted})
        if factor.label in wanted_labels or (factor.kind, factor.label) in seen:
            continue

        if factor.kind == "stage":
            mine = _stage_parts(factor.label)
            satisfied = False
            for want in wanted:
                theirs = _stage_parts(want.label)
                if not mine or not theirs:
                    continue
                if mine[0] == theirs[0]:
                    # Same base stage. A substage of the asked parent, the
                    # bare parent of an asked substage, or the same substage.
                    if not theirs[1] or not mine[1] or mine[1] == theirs[1]:
                        satisfied = True
                    elif want.label in sentence_labels:
                        satisfied = True   # names IIIA as well as IIIB
                elif not theirs[1] and theirs[0] in stages_named(explicit):
                    satisfied = True       # a range or list that includes it
            if satisfied:
                continue

        elif factor.kind == "biomarker":
            if factor.label.endswith(" Status"):
                continue                   # marker named, no value stated
            if any(label in sentence_labels for label in wanted_labels):
                continue                   # the asked value is here too
            if (factor.label == "Estrogen Receptor-Positive Disease"
                    and "Hormone Receptor-Positive Disease" in wanted_labels):
                continue

        seen.add((factor.kind, factor.label))
        conflicts.append((factor.kind, factor.label, wanted_labels))
    return conflicts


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
