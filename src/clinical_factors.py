"""
Clinical factor recognition for multi-factor oncology questions.

    "Stage II HER2-positive breast cancer with no prior chemotherapy - what does
     the documentation say about treatment approaches?"

names four things a retriever should look up separately: a CANCER TYPE (breast),
a STAGE (II), a BIOMARKER STATUS (HER2-positive) and a TREATMENT HISTORY (no
prior chemotherapy). Sent as one query, those factors dilute each other in the
cross-encoder exactly the way bundled sub-questions did (see decomposition.py):
one logit for the whole query, so a passage that touches all four shallowly
outranks the passage that states what PDQ lists for HER2-positive disease.

WHAT THIS MODULE DOES, AND THE LINE IT DOES NOT CROSS
-----------------------------------------------------
It RECOGNISES factors named in a question and builds one retrieval query per
factor. It also answers one narrow question in code: which retrieved blocks
mention two or more of the factors TOGETHER. That is what keeps the answer's
"How These Factors Connect" section honest - the model may only report a
combination a single source states, and this module tells it which sources (if
any) do.

It does NOT weigh factors, rank treatments, or combine facts from separate
sources into a conclusion about a combination. That is a deliberate design
boundary, not a missing feature: a system that joined "PDQ lists X for stage II"
to "PDQ lists Y for HER2-positive disease" into "so stage II HER2-positive
disease is treated with X plus Y" would be doing clinical reasoning the
documentation never did, and presenting it with the documentation's authority.

Recognition is by deterministic regex lexicons, the same standard as the clause
rules: no model call, the same question always yields the same factors, and the
match that produced each factor is recorded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --------------------------------------------------------------------------
# The factor record
# --------------------------------------------------------------------------
KINDS = ("cancer_type", "stage", "biomarker", "treatment_history")


@dataclass(frozen=True)
class ClinicalFactor:
    kind: str            # one of KINDS
    label: str           # display form, used as the section heading
    span: str            # the text as written in the question
    query_phrase: str    # words this factor contributes to its retrieval query
    block_pattern: str   # regex that detects the factor in a source block

    def mentioned_in(self, text: str) -> bool:
        return re.search(self.block_pattern, text, re.IGNORECASE) is not None


# --------------------------------------------------------------------------
# Lexicons
# --------------------------------------------------------------------------
# Cancer types: (question pattern, canonical name). Order matters: the first
# match at a position wins, so "non-Hodgkin" is tested before "Hodgkin".
# The pattern consumes the whole phrase ("non-small cell lung cancer", not just
# "non-small cell") so no fragment of it leaks into the query's intent words.
_CANCER_TYPES: list[tuple[str, str, str]] = [
    (r"\bnon[- ]?hodgkin(?:'?s)?(?:\s+lymphoma)?", "non-Hodgkin lymphoma", "Non-Hodgkin Lymphoma"),
    (r"\bhodgkin(?:'?s)?(?:\s+lymphoma)?", "Hodgkin lymphoma", "Hodgkin Lymphoma"),
    (r"\bbreast(?:\s+cancer)?\b", "breast cancer", "Breast Cancer"),
    # SMALL CELL lung cancer is a different disease from non-small cell, and is
    # not in the corpus. Recognised as its own type - tested BEFORE the NSCLC
    # entry, and unable to match inside "non-small cell" - so an SCLC question
    # is never anchored to the NSCLC summary.
    (r"(?<![-\w])(?<!non )small[- ]cell(?:\s+lung)?(?:\s+cancer)?\b|\bSCLC\b",
     "small cell lung cancer", "Small Cell Lung Cancer"),
    (r"\bnon[- ]?small[- ]cell(?:\s+lung)?(?:\s+cancer)?\b|\bNSCLC\b|\blung(?:\s+cancer)?\b",
     "non-small cell lung cancer", "Non-Small Cell Lung Cancer"),
    (r"\bcolo(?:n|rectal)(?:\s+cancer)?\b", "colon cancer", "Colon Cancer"),
    (r"\bprostate(?:\s+cancer)?\b", "prostate cancer", "Prostate Cancer"),
    # ONLY acute myeloid. A bare "leukemia" used to map here, which anchored
    # "chronic lymphocytic leukemia" - a different disease, not in the corpus -
    # to the AML summary. Other leukemias are left unrecognised.
    (r"\bacute myeloid(?:\s+leuka?emia)?\b|\bAML\b",
     "acute myeloid leukemia", "Acute Myeloid Leukemia"),
    (r"\bpancrea(?:s|tic)(?:\s+cancer)?\b", "pancreatic cancer", "Pancreatic Cancer"),
    (r"\bmelanoma\b", "melanoma", "Melanoma"),
]

_ROMAN = {"0": "0", "1": "I", "2": "II", "3": "III", "4": "IV"}
_STAGE_RE = re.compile(
    r"\bstage\s+(?P<stage>IV|I{1,3}|0|[1-4])(?P<sub>[ABC])?\b", re.IGNORECASE
)
_IN_SITU_RE = re.compile(r"\b(?:carcinoma\s+)?in[- ]situ\b|\bDCIS\b", re.IGNORECASE)
_METASTATIC_RE = re.compile(r"\bmetastatic\b|\bmetastases\b", re.IGNORECASE)

# Biomarkers: (question pattern, canonical name, block pattern, needs_status).
# Short tokens (ER, PR, HR) are only recognised WITH a status word, because on
# their own they are too common to mean a receptor ("PR" in a press release).
_MARKERS: list[tuple[str, str, str, bool]] = [
    (r"HER-?2|ERBB2", "HER2", r"\bHER-?2\b|\bERBB2\b", False),
    (r"EGFR", "EGFR", r"\bEGFR\b", False),
    (r"ALK", "ALK", r"\bALK\b", False),
    (r"ROS1", "ROS1", r"\bROS1\b", False),
    (r"KRAS", "KRAS", r"\bKRAS\b", False),
    (r"BRAF", "BRAF", r"\bBRAF\b", False),
    (r"BRCA[12]?", "BRCA", r"\bBRCA[12]?\b", False),
    (r"PD-?L1", "PD-L1", r"\bPD-?L1\b", False),
    (r"MSI-H|microsatellite[- ]instability(?:-high)?", "MSI-H", r"\bMSI-H\b|microsatellite instability", False),
    (r"dMMR|mismatch[- ]repair(?:[- ]deficient)?", "dMMR", r"\bdMMR\b|mismatch repair", False),
    (r"FLT3", "FLT3", r"\bFLT3\b", False),
    (r"NPM1", "NPM1", r"\bNPM1\b", False),
    (r"IDH[12]?", "IDH", r"\bIDH[12]?\b", False),
    (r"CD30", "CD30", r"\bCD30\b", False),
    (r"hormone[- ]receptor|HR", "Hormone Receptor", r"hormone receptor|\bHR[- ]?(?:positive|negative|\+)", True),
    (r"estrogen[- ]receptor|ER", "Estrogen Receptor", r"estrogen receptor|\bER[- ]?(?:positive|negative|\+)", True),
    (r"progesterone[- ]receptor|PR", "Progesterone Receptor", r"progesterone receptor|\bPR[- ]?(?:positive|negative|\+)", True),
]
_STATUS = (
    r"(?P<status>positive|negative|\+|mutated|mutations?|mutant|amplified|"
    r"amplification|overexpress\w*|low|high|wild[- ]type|fusions?|rearranged|"
    r"rearrangements?|altered|alterations?|deficient|expression|expressing)"
)
_TRIPLE_NEGATIVE_RE = re.compile(r"\btriple[- ]negative\b", re.IGNORECASE)

_TREATMENTS = (
    r"(?P<tx>chemotherapy|chemo|radiation(?:\s+therapy)?|radiotherapy|surgery|"
    r"immunotherapy|hormone therapy|endocrine therapy|targeted therapy|"
    r"trastuzumab|treatment|therapy)"
)
_NEVER_TREATED_RE = re.compile(
    r"\b(?:no|without|never had|not previously had)\s+(?:any\s+)?(?:prior|previous)?\s*"
    + _TREATMENTS, re.IGNORECASE,
)
_PREVIOUSLY_TREATED_RE = re.compile(
    r"\b(?:after|following|previously treated with|prior|previous|"
    r"progress(?:ed|ion) (?:on|after))\s+" + _TREATMENTS, re.IGNORECASE,
)
_NAIVE_RE = re.compile(r"\btreatment[- ]na[iï]ve\b|\bpreviously untreated\b|\buntreated\b", re.IGNORECASE)
# "relapsed or refractory" is consumed whole, so "refractory" does not leak into
# the query's intent words.
_RELAPSED_RE = re.compile(
    r"\b(?:relapsed|refractory|recurrent)"
    r"(?:\s*(?:or|and|/)\s*(?:relapsed|refractory|recurrent))?\b",
    re.IGNORECASE,
)

_TX_BLOCK = {
    "chemo": r"chemotherap", "chemotherapy": r"chemotherap",
    "radiation": r"radiation|radiotherap", "radiation therapy": r"radiation|radiotherap",
    "radiotherapy": r"radiation|radiotherap",
}

# Words that carry no retrievable intent once the factors are removed.
_META = frozenset({
    "what", "which", "how", "why", "when", "where", "who", "does", "do", "is",
    "are", "was", "were", "the", "a", "an", "of", "for", "to", "in", "on", "with",
    "about", "and", "or", "documentation", "document", "documents", "say",
    "says", "said", "tell", "pdq", "summary", "summaries", "information",
    "describe", "describes", "cancer", "disease", "patients", "patient", "any",
    "that", "this", "these", "there", "has", "have", "had", "no", "prior",
    "previous", "who", "whose", "it", "its", "their", "be", "can", "list",
    "lists", "listed", "retrieved", "sources", "source", "according",
    "documented", "options", "option",
})


def _title(text: str) -> str:
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in text.split())


def _add(found: list, factor: ClinicalFactor) -> None:
    if all(f.label != factor.label for f in found):
        found.append(factor)


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------
def extract_factors(question: str) -> list[ClinicalFactor]:
    """Every clinical factor named in the question, in the order found."""
    found: list[ClinicalFactor] = []

    # Cancer types. A question naming "non-Hodgkin" must not also yield Hodgkin.
    claimed: list[tuple[int, int]] = []
    for pattern, name, display in _CANCER_TYPES:
        for match in re.finditer(pattern, question, re.IGNORECASE):
            if any(s <= match.start() < e for s, e in claimed):
                continue
            claimed.append(match.span())
            _add(found, ClinicalFactor("cancer_type", display, match.group(0), name, pattern))

    # Stage.
    for match in _STAGE_RE.finditer(question):
        roman = _ROMAN.get(match.group("stage").upper(), match.group("stage").upper())
        sub = (match.group("sub") or "").upper()
        label = f"Stage {roman}{sub}"
        # A block mentions this stage if it names it, including inside a list
        # such as "Stages I, II, and III".
        block = rf"\bstages?\b[^.;:\n]{{0,40}}?\b{roman}(?:[ABC])?\b"
        _add(found, ClinicalFactor("stage", label, match.group(0), f"stage {roman}{sub}", block))
    if _IN_SITU_RE.search(question):
        span = _IN_SITU_RE.search(question).group(0)
        _add(found, ClinicalFactor("stage", "Carcinoma In Situ", span,
                                   "carcinoma in situ stage 0", r"in situ|\bDCIS\b|\bstage 0\b"))
    if _METASTATIC_RE.search(question):
        span = _METASTATIC_RE.search(question).group(0)
        _add(found, ClinicalFactor("stage", "Metastatic Disease", span,
                                   "metastatic stage IV", r"metasta|\bstage IV\b"))

    # Biomarkers.
    if _TRIPLE_NEGATIVE_RE.search(question):
        span = _TRIPLE_NEGATIVE_RE.search(question).group(0)
        _add(found, ClinicalFactor("biomarker", "Triple-Negative Disease", span,
                                   "triple-negative", r"triple[- ]negative|\bTNBC\b"))
    for q_pattern, name, block, needs_status in _MARKERS:
        regex = re.compile(rf"\b(?:{q_pattern})(?:\s*(?:V600E|G12C))?[\s\-–—]*{_STATUS}?", re.IGNORECASE)
        for match in regex.finditer(question):
            status = (match.group("status") or "").lower()
            if needs_status and not status:
                continue
            # A STATUS-SPECIFIC factor must be detected with its status. The
            # bare marker pattern once let "HER2-negative" text count as a
            # mention of HER2-POSITIVE disease, so a block about the opposite
            # subtype was offered as evidence for a connection.
            if status in ("positive", "+", "overexpressing", "overexpression"):
                label, phrase = f"{name}-Positive Disease", f"{name}-positive"
                block = rf"(?:{block})[\s\-–—]*(?:positive|\+|overexpress\w*|amplif\w*)"
            elif status == "negative":
                label, phrase = f"{name}-Negative Disease", f"{name}-negative"
                block = rf"(?:{block})[\s\-–—]*negative"
            elif status == "low":
                label, phrase = f"{name}-Low Disease", f"{name}-low"
                block = rf"(?:{block})[\s\-–—]*low"
            elif status.startswith(("mutat", "mutant", "altered", "alteration")):
                label, phrase = f"{name} Mutation", f"{name} mutation"
            elif status.startswith(("fusion", "rearrang")):
                label, phrase = f"{name} Rearrangement", f"{name} rearrangement fusion"
            elif status:
                label, phrase = f"{name} {_title(status)}", f"{name} {status}"
            elif name in ("MSI-H", "dMMR"):
                # The name already is the status (MSI-H = instability-HIGH).
                label, phrase = f"{name} Disease", name
            else:
                label, phrase = f"{name} Status", name
            _add(found, ClinicalFactor("biomarker", label, match.group(0).strip(), phrase, block))
            break

    # Treatment history.
    # Treatment-history block patterns require HISTORY language, not merely a
    # mention of the therapy: a block that says "immunotherapy" somewhere is
    # not a statement about patients who HAVE HAD immunotherapy. The loose form
    # flagged a genomic-classification block as evidence for "Prior Immunotherapy".
    for match in _NEVER_TREATED_RE.finditer(question):
        tx = match.group("tx").lower()
        tx_name = "chemotherapy" if tx == "chemo" else tx
        tx_re = _TX_BLOCK.get(tx, re.escape(tx_name))
        block = (rf"previously untreated|untreated|treatment[- ]na[iï]ve|"
                 rf"(?:{tx_re})\w*[- ]na[iï]ve|no prior (?:\w+ )?(?:{tx_re})")
        _add(found, ClinicalFactor(
            "treatment_history", f"No Prior {_title(tx_name)}", match.group(0),
            f"previously untreated no prior {tx_name}", block,
        ))
    for match in _PREVIOUSLY_TREATED_RE.finditer(question):
        tx = match.group("tx").lower()
        tx_name = "chemotherapy" if tx == "chemo" else tx
        if any(f.kind == "treatment_history" and tx_name in f.label.lower() for f in found):
            continue   # already captured as "no prior <tx>"
        tx_re = _TX_BLOCK.get(tx, re.escape(tx_name))
        block = (rf"(?:after|following|prior|previous(?:ly)?(?: treated with)?|"
                 rf"progress\w* (?:on|after)|refractory to|pretreated with)\W+"
                 rf"(?:\w+\W+){{0,4}}?(?:{tx_re})|(?:{tx_re})\w*[- ](?:pretreated|refractory|experienced)")
        _add(found, ClinicalFactor(
            "treatment_history", f"Prior {_title(tx_name)}", match.group(0),
            f"previously treated with {tx_name}", block,
        ))
    if _NAIVE_RE.search(question) and not any(f.kind == "treatment_history" for f in found):
        span = _NAIVE_RE.search(question).group(0)
        _add(found, ClinicalFactor("treatment_history", "Previously Untreated Disease", span,
                                   "previously untreated treatment-naive",
                                   r"previously untreated|untreated|na[iï]ve"))
    if _RELAPSED_RE.search(question):
        span = _RELAPSED_RE.search(question).group(0)
        _add(found, ClinicalFactor("treatment_history", "Relapsed or Refractory Disease", span,
                                   "relapsed refractory recurrent",
                                   r"relapse|refractory|recurren"))
    return found


def cancer_types(factors: list[ClinicalFactor]) -> list[ClinicalFactor]:
    return [f for f in factors if f.kind == "cancer_type"]


def section_factors(factors: list[ClinicalFactor]) -> list[ClinicalFactor]:
    """The factors that get their own retrieval pass and answer section.

    A single cancer type is the ANCHOR, not a section: it goes into every query
    so "Stage II" is looked up as stage II BREAST cancer, and a heading "What the
    Documentation Says About Breast Cancer" beside "About Stage II" would just
    restate the anchor. Two or more cancer types are themselves the comparison,
    so each gets a section.
    """
    types = cancer_types(factors)
    others = [f for f in factors if f.kind != "cancer_type"]
    return (types + others) if len(types) > 1 else others


def is_multi_factor(factors: list[ClinicalFactor], minimum: int = 2) -> bool:
    return len(section_factors(factors)) >= minimum


def _intent_words(question: str, factors: list[ClinicalFactor]) -> str:
    """What the question asks ABOUT the factors, with the factors removed."""
    text = question
    for factor in sorted(factors, key=lambda f: -len(f.span)):
        text = re.sub(re.escape(factor.span), " ", text, flags=re.IGNORECASE)
    words = [w.strip(",.?;:()\"'—–-") for w in text.split()]
    kept = [w for w in words if w and w.lower() not in _META]
    return " ".join(kept[:6]) or "treatment options"


def factor_queries(question: str, factors: list[ClinicalFactor]) -> list[tuple[ClinicalFactor, str]]:
    """One retrieval query per section factor.

    query = <factor phrase> + <anchor cancer type> + <what is asked>

    "Stage II HER2-positive breast cancer with no prior chemotherapy - what does
     the documentation say about treatment approaches?" yields
        "stage II breast cancer treatment approaches"
        "HER2-positive breast cancer treatment approaches"
        "previously untreated no prior chemotherapy breast cancer treatment approaches"
    Each is single-factor, the regime in which the cross-encoder is reliable.
    """
    intent = _intent_words(question, factors)
    types = cancer_types(factors)
    anchor = types[0].query_phrase if len(types) == 1 else ""
    queries = []
    for factor in section_factors(factors):
        parts = [factor.query_phrase]
        if factor.kind != "cancer_type" and anchor:
            parts.append(anchor)
        parts.append(intent)
        queries.append((factor, " ".join(p for p in parts if p).strip()))
    return queries


# Tiers organised BY CANCER TYPE. A chunk from one of these belongs to exactly
# one cancer's PDQ summary; wikipedia_general is organised by concept instead.
_PER_CANCER_TIERS = frozenset({"patient_facing", "clinical_reference"})


def keep_anchor_documents(items: list, factors: list[ClinicalFactor]) -> tuple[list, list]:
    """Drop PDQ chunks from a different cancer than the one the question names.

    Measured on "Stage II HER2-positive breast cancer with no prior
    chemotherapy": the "No Prior Chemotherapy" pass retrieved "Treatment of
    Newly Diagnosed AML", because "previously untreated" matches AML text too,
    and it reached the context of a breast cancer answer. The prompt forbids
    using another cancer's material, but the right place to stop it is before
    the prompt. Applies only when exactly ONE cancer type is named (with two or
    more, each is its own factor and both are wanted). Matched by the cancer
    type's own pattern against the document title, so no second vocabulary.
    Returns (kept, dropped).
    """
    types = cancer_types(factors)
    if len(types) != 1:
        return list(items), []
    anchor = types[0]
    kept, dropped = [], []
    for item in items:
        chunk = item.chunk
        if chunk.source_tier in _PER_CANCER_TIERS and not anchor.mentioned_in(chunk.title):
            dropped.append(item)
        else:
            kept.append(item)
    return kept, dropped


def blocks_mentioning_several(
    blocks: list, factors: list[ClinicalFactor]
) -> dict[int, list[str]]:
    """Block number -> section-factor labels it mentions, for blocks naming 2+.

    This is the whole evidence base for "How These Factors Connect". A
    connection may be reported only if a SINGLE block states it; two blocks that
    each mention one factor support no claim about the pair. The anchor cancer
    type is excluded - every block from that cancer's summary mentions it, so it
    would make every block look like a combination.
    """
    targets = section_factors(factors)
    found: dict[int, list[str]] = {}
    for block in blocks:
        text = f"{block.section}\n{block.text}"
        labels = [f.label for f in targets if f.mentioned_in(text)]
        if len(labels) >= 2:
            found[block.number] = labels
    return found


# --------------------------------------------------------------------------
# Checking the answer's connections section
# --------------------------------------------------------------------------
NO_COMBINATION_SENTENCE = (
    "The retrieved documentation does not describe these factors in combination."
)
CONNECT_HEADING = "How These Factors Connect"


def check_connections(answer: str, several: dict[int, list[str]]) -> dict:
    """Did the connections section stay inside what single sources state?

    Measured, not assumed, the same way disclaimer compliance is: the prompt
    tells the model which blocks may support a connection, and this reports
    whether it kept to them.
    """
    match = re.search(
        rf"^##\s*{re.escape(CONNECT_HEADING)}\s*$(.*?)(?=^##\s|\Z)",
        answer, re.MULTILINE | re.DOTALL,
    )
    if not match:
        return {"section_present": False, "cited": [], "outside_allowed": [],
                "states_no_combination": False, "compliant": False}
    body = match.group(1)
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", body)})
    outside = [n for n in cited if n not in several]
    says_none = NO_COMBINATION_SENTENCE.lower() in body.lower()
    if several:
        compliant = not outside and (bool(cited) or says_none)
    else:
        compliant = says_none and not cited
    return {"section_present": True, "cited": cited, "outside_allowed": outside,
            "states_no_combination": says_none, "compliant": compliant}


# --------------------------------------------------------------------------
# Factor-value citation check (the FACTOR-VALUE RULE, measured)
# --------------------------------------------------------------------------
# The prompt rule says: under a factor value, cite only passages about THAT
# value, never an adjacent value of the same factor. This checks it, sentence by
# sentence, for EVERY factor category - so a prompt change that reintroduces a
# misfile fails a test instead of waiting for someone to read the answer.
#
# What it does NOT catch, stated so it is not over-trusted: a sentence that
# names the right value but attaches the wrong option to it (the AML case of
# "maintenance chemotherapy" filed under FLT3 when the source tied only
# midostaurin to FLT3). That needs a human reading the source.
_ROMAN_ORDER = ("0", "I", "II", "III", "IV")
_STAGE_MENTION_RE = re.compile(
    # Separators repeat: "I, II, and III" has ", and" - two in a row.
    r"\bstages?\s+((?:(?:0|IV|I{1,3}|[1-4])[ABC]?(?:\s*(?:,|and|or|to|through|-|–)\s*)*)+)",
    re.IGNORECASE,
)
_STAGE_TOKEN_RE = re.compile(r"\b(IV|I{1,3}|0|[1-4])[ABC]?\b", re.IGNORECASE)


def stages_named(text: str) -> set[str]:
    """Roman base stages a text names, expanding lists and ranges.

    "stages I, II, and III" -> {I, II, III}; "stage IIIA" -> {III};
    "metastatic" -> {IV}; "in situ" -> {0}; "stages I through III" -> {I, II, III}.
    """
    found: set[str] = set()
    for match in _STAGE_MENTION_RE.finditer(text):
        span = match.group(1)
        tokens = [_ROMAN.get(t.upper(), t.upper()) for t in _STAGE_TOKEN_RE.findall(span)]
        found.update(tokens)
        if re.search(r"\bthrough\b|\bto\b|[-–]", span) and len(tokens) >= 2:
            lo, hi = _ROMAN_ORDER.index(tokens[0]), _ROMAN_ORDER.index(tokens[-1])
            found.update(_ROMAN_ORDER[lo:hi + 1])
    if re.search(r"\bmetasta", text, re.IGNORECASE):
        found.add("IV")
    if re.search(r"\bin situ\b|\bDCIS\b", text, re.IGNORECASE):
        found.add("0")
    return found


def _own_stage(factor: ClinicalFactor) -> str | None:
    if factor.label == "Metastatic Disease":
        return "IV"
    if factor.label == "Carcinoma In Situ":
        return "0"
    match = re.match(r"Stage (0|IV|I{1,3})", factor.label)
    return match.group(1) if match else None


def conflicting_value(factor: ClinicalFactor, sentence: str) -> str | None:
    """A DIFFERENT value of the same factor named in `sentence`, or None.

    Only reported when the sentence does not ALSO name the factor's own value:
    "stages I, II, and III" under Stage II is a range that includes it.
    """
    if factor.kind == "stage":
        own = _own_stage(factor)
        named = stages_named(sentence)
        if own and named and own not in named:
            return "stage " + "/".join(sorted(named))
        return None

    if factor.kind == "biomarker":
        marker = factor.label.split("-")[0].split(" ")[0]
        m = re.escape(marker).replace("HER2", "HER-?2")
        if factor.label.endswith(("Mutation", "Rearrangement")):
            # For a mutation factor the marker name alone ("BRAF") cannot count as
            # naming the value: "wild-type BRAF melanoma" names the marker and
            # the OPPOSITE value. So the conflict is checked first, and only an
            # explicit mutation word overrides it.
            wild = re.search(rf"wild[- ]type\s+{m}\b|\b{m}\b[\s\-–—]*wild[- ]type|without (?:an? )?{m}"
                             rf"|\b{m}[\s\-–—]*negative", sentence, re.IGNORECASE)
            explicit = re.search(r"mutat|variant|V600|G12C|fusion|rearrang|alteration|altered|pathogenic",
                                 sentence, re.IGNORECASE)
            return wild.group(0) if wild and not explicit else None
        if factor.mentioned_in(sentence):
            return None
        if factor.label.endswith("-Positive Disease"):
            other = rf"\b{m}[\s\-–—]*(?:negative|low)\b|triple[- ]negative"
        elif factor.label.endswith("-Negative Disease"):
            other = rf"\b{m}[\s\-–—]*(?:positive|\+)|\b{m}[\s\-–—]*(?:overexpress|amplif)\w*"
        elif factor.label.endswith("-Low Disease"):
            other = rf"\b{m}[\s\-–—]*(?:positive|negative|\+)"
        elif factor.label in ("MSI-H Disease", "dMMR Disease"):
            other = r"microsatellite[- ]stable|\bMSS\b|\bpMMR\b|mismatch repair[- ]proficient"
        else:   # mutation / rearrangement
            # Status can come BEFORE the marker ("wild-type BRAF melanoma") - the
            # marker-first form alone missed a wild-type sentence under a
            # "BRAF Mutation" heading.
            other = (rf"\b{m}\b[\s\-–—]*(?:wild[- ]type|negative)|without (?:an? )?{m}"
                     rf"|wild[- ]type\s+{m}\b")
        hit = re.search(other, sentence, re.IGNORECASE)
        return hit.group(0) if hit else None

    if factor.kind == "treatment_history":
        if factor.mentioned_in(sentence):
            return None
        if factor.label.startswith(("No Prior", "Previously Untreated")):
            other = (r"previously treated|pretreated|relaps|refractory|recurren|second-line|"
                     r"progress(?:ed|ive|ion)")
        elif factor.label.startswith("Prior"):
            other = (r"previously untreated|\buntreated\b|newly diagnosed|first-line|"
                     r"treatment[- ]na[iï]ve|initial treatment")
        elif factor.label.startswith("Relapsed"):
            other = r"newly diagnosed|\buntreated\b|remission induction|first-line|in remission"
        else:
            return None
        hit = re.search(other, sentence, re.IGNORECASE)
        return hit.group(0) if hit else None
    return None


_CITATION_RE = re.compile(r"\[(\d+)\]")


def _norm_heading(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _section_body(answer: str, heading: str) -> str | None:
    """Body under a '## heading', matched with punctuation normalised.

    Exact matching once let a model typo ("## What. the Documentation Says
    About No Prior Chemotherapy") hide a whole section - and every citation in
    it - from the check.
    """
    target = _norm_heading(heading)
    lines = answer.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("##") and _norm_heading(line.lstrip("#")) == target:
            body = []
            for nxt in lines[i + 1:]:
                if nxt.startswith("## "):
                    break
                body.append(nxt)
            return "\n".join(body)
    return None


def _units(body: str) -> list[str]:
    """Bullets and sentences: the unit a citation vouches for."""
    units: list[str] = []
    for line in body.splitlines():
        line = line.strip().lstrip("-*").strip()
        if line:
            units.extend(u for u in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", line) if u.strip())
    return units


def check_factor_citations(answer: str, blocks: list, factors: list[ClinicalFactor]) -> dict:
    """Check every citation under every factor heading against its value.

    Verdict per citation:
      ok          - the cited block mentions the value, and the sentence names
                    no different value of the same factor
      misfiled    - the sentence is about a DIFFERENT value of the factor
      unsupported - the cited block never mentions the value at all
    An UNCITED line naming a different value is the rule's permitted
    "the documentation also covers..." note, and is recorded, not failed.
    """
    from .llm_provider import factor_heading

    by_number = {b.number: b for b in blocks}
    report: dict = {"sections": [], "passed": True}
    for factor in section_factors(factors):
        if factor.kind == "cancer_type":
            continue
        body = _section_body(answer, factor_heading(factor.label))
        section = {"factor": factor.label, "present": body is not None,
                   "citations": [], "uncited_other_value_notes": []}
        for unit in _units(body or ""):
            numbers = [int(n) for n in _CITATION_RE.findall(unit)]
            conflict = conflicting_value(factor, unit)
            if not numbers:
                if conflict:
                    section["uncited_other_value_notes"].append(unit)
                continue
            for n in numbers:
                block = by_number.get(n)
                block_text = f"{block.section}\n{block.text}" if block else ""
                if conflict:
                    verdict = "misfiled"
                elif block is None or not factor.mentioned_in(block_text):
                    verdict = "unsupported"
                else:
                    verdict = "ok"
                section["citations"].append({
                    "citation": n, "verdict": verdict, "conflict": conflict,
                    "block_section": block.section if block else None,
                    "sentence": unit,
                })
        # A factor section that is missing cannot pass: an absent heading once
        # made a section's citations invisible and the section count as clean.
        section["passed"] = section["present"] and all(
            c["verdict"] == "ok" for c in section["citations"])
        report["passed"] &= section["passed"]
        report["sections"].append(section)
    return report
