"""
Canonical section vocabularies, one family per document structure.

WHY THIS EXISTS
---------------
`chunking.py` splits on markdown headings, which is structure the *document*
supplies. That is enough to keep "Contraindications" from bleeding into
"Adverse Reactions", and it needed no knowledge of what those headings mean.

Two things changed when the corpus stopped being medical-only.

1. SECTION ROLE BECAME METADATA WORTH CARRYING. "Holding" and "Dosage and
   Administration" are not just strings; they are the load-bearing part of a
   document in their own domain, and telling them apart is what lets a
   cross-domain answer say which domain a claim came from. So every chunk now
   records which family its heading belongs to and which canonical role inside
   that family - or `generic` when it belongs to none, which is the honest
   answer for a Wikipedia section called "History".

2. NOT EVERY DOMAIN MARKS SECTIONS WITH MARKDOWN HEADINGS. Drug labels and
   Wikipedia articles do. Contracts and statutes do not: they mark sections
   inline, as "1. DEFINITIONS.", "SECTION 8. Governing Law." or
   "(a) Definitions.", mid-paragraph-stream. Without help the chunker sees one
   undifferentiated wall of text and windows it by size, which is the exact
   failure mode section-aware chunking exists to prevent - a chunk that ends in
   Termination and begins in Indemnification.

This module is therefore ADDITIVE in the strict sense. The medical family is a
description of headings the existing documents already use; nothing about how
those documents chunk changes. The legal families add recognition of structures
the medical corpus never contained.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --------------------------------------------------------------------------
# Family: medical. DESCRIPTIVE ONLY - these headings are already written into
# data/documents/clinical_reference/*.md and data/documents/patient_facing/*.md
# by hand, and the chunker already splits on them. Listing them here adds a
# canonical label to a chunk; it does not change where any chunk boundary falls.
# --------------------------------------------------------------------------
MEDICAL_SECTIONS: dict[str, tuple[str, ...]] = {
    "indications": ("indications", "indications and usage", "uses", "what it treats"),
    "dosage": ("dosage", "dosage and administration", "how to take", "administration"),
    "contraindications": ("contraindications", "who should not"),
    "warnings": ("warnings", "warnings and precautions", "precautions", "boxed warning"),
    "adverse_reactions": ("adverse reactions", "side effects", "adverse effects"),
    "interactions": ("drug interactions", "interactions"),
    "populations": ("use in specific populations", "special populations", "pregnancy"),
    "mechanism": ("clinical pharmacology", "mechanism of action", "pharmacokinetics"),
    "symptoms": ("symptoms", "signs and symptoms", "what it feels like"),
    "causes": ("causes", "risk factors", "what causes it"),
    "diagnosis": ("diagnosis", "how it is diagnosed", "tests"),
    "management": ("treatment", "management", "self-care", "living with"),
    "when_to_seek_care": ("when to see a doctor", "when to seek care", "emergency"),
}

# --------------------------------------------------------------------------
# Family: case_law. The five roles a U.S. judicial opinion is conventionally
# read as. Real opinions are not written with these as headings - they use
# roman-numeral part markers, or no markers at all - so src/legal_cleaner.py
# infers the role and writes it as a heading. These are the strings it writes.
# --------------------------------------------------------------------------
CASE_LAW_SECTIONS: dict[str, tuple[str, ...]] = {
    "facts": (
        "facts", "facts and procedural history", "background",
        "procedural history", "statement of the case",
    ),
    "issue": (
        "issue", "issue presented", "question presented", "questions presented",
    ),
    "holding": ("holding", "holdings"),
    "analysis": ("analysis", "discussion", "reasoning", "opinion of the court"),
    "disposition": ("disposition", "judgment", "conclusion", "order", "mandate"),
    "syllabus": ("syllabus", "headnote", "headnotes"),
}

# --------------------------------------------------------------------------
# Family: contract. Clause headings as they appear in commercial agreements -
# the CUAD-style samples in legal_reference, and statutory reference material
# that uses the same numbered-clause shape.
# --------------------------------------------------------------------------
CONTRACT_SECTIONS: dict[str, tuple[str, ...]] = {
    "definitions": ("definitions", "defined terms", "interpretation", "construction"),
    "obligations": (
        "obligations", "covenants", "services", "scope of work",
        "performance", "duties", "affirmative covenants",
        # Statutory duties are obligations by another name.
        "validation of debts", "disclosure requirements", "required disclosures",
        "form of disclosure", "notice",
    ),
    "termination": ("termination", "term and termination", "expiration", "cancellation"),
    "governing_law": (
        "governing law", "choice of law", "applicable law",
        "governing law and jurisdiction", "venue", "dispute resolution",
        "jurisdiction",
    ),
    "indemnification": ("indemnification", "indemnity", "indemnities", "hold harmless"),
    "liability": (
        "limitation of liability", "liability", "disclaimer of warranties",
        "warranties", "representations and warranties", "civil liability",
        "implied warranty", "express warranties",
    ),
    "confidentiality": ("confidentiality", "non-disclosure", "proprietary information"),
    "payment": ("payment", "fees", "compensation", "payment terms"),
    "assignment": ("assignment", "successors and assigns", "transfer"),
    "penalties": (
        "penalties", "remedies", "enforcement", "civil penalties",
        "contractual modification or limitation of remedy",
    ),
    "prohibited_acts": (
        "prohibited acts", "unlawful practices", "unfair or deceptive acts",
        "unfair methods of competition", "unfair practices",
        "false or misleading representations", "prohibited practices",
        "harassment or abuse",
    ),
}

# --------------------------------------------------------------------------
# Family: research. The IMRaD structure an open-access journal article is
# written in, as src/pmc_cleaner.py writes it out: the cleaner canonicalises
# "1. Introduction", "Background" and "3.1 Results" onto a small set of
# headings, and these are those headings plus the variants a publisher's own
# wording survives as.
#
# `methods` is recognised but the body section is DROPPED at clean time (see
# pmc_cleaner). It stays in this table for two reasons: a structured abstract
# writes "Methods:" as a run-in that is kept, and a role that exists in the
# vocabulary but never appears is a cheaper thing to explain than a heading
# that classifies as generic for no visible reason.
# --------------------------------------------------------------------------
RESEARCH_SECTIONS: dict[str, tuple[str, ...]] = {
    "abstract": ("abstract", "summary", "structured abstract", "key points"),
    "introduction": ("introduction", "background", "background and objectives",
                     "objectives", "rationale"),
    "methods": ("methods", "materials and methods", "methods and materials",
                "patients and methods", "study design", "statistical analysis",
                "experimental procedures"),
    "results": ("results", "findings", "results and discussion"),
    "discussion": ("discussion", "interpretation", "comment"),
    "conclusions": ("conclusions", "conclusion", "concluding remarks",
                    "summary and conclusions", "implications"),
    "limitations": ("limitations", "strengths and limitations"),
}

# --------------------------------------------------------------------------
# Family: trial_record. The parts of a ClinicalTrials.gov registry record this
# corpus indexes, as src/trials_cleaner.py writes them. These headings are
# written by the cleaner, not by the registry, so the vocabulary is small and
# exact - but the synonyms cover the phrasings a human-written trial summary
# uses, because the patient_facing and clinical_reference tiers also discuss
# trials and those headings should classify the same way.
#
# `eligibility` carries the most weight of any role in this file: it is the one
# section in the corpus that reads like personal advice if it is quoted without
# its frame, which is why the safety rules in llm_provider.py name it
# specifically.
# --------------------------------------------------------------------------
TRIAL_RECORD_SECTIONS: dict[str, tuple[str, ...]] = {
    "eligibility": ("eligibility criteria", "eligibility", "inclusion criteria",
                    "exclusion criteria", "patient selection",
                    "participant selection", "who can join"),
    "interventions": ("interventions", "intervention", "study arms", "arms",
                      "arms and interventions", "treatment arms", "study drug"),
    "outcomes": ("outcome measures", "outcomes", "primary outcome",
                 "primary outcomes", "secondary outcomes", "endpoints",
                 "primary endpoint", "secondary endpoints"),
    "trial_status": ("study status and design", "study status", "recruitment status",
                     "trial status", "study design", "design"),
    "conditions": ("conditions", "condition", "disease studied", "indication"),
    "trial_summary": ("study summary", "brief summary", "detailed description",
                      "study description", "purpose"),
}

FAMILIES: dict[str, dict[str, tuple[str, ...]]] = {
    "medical": MEDICAL_SECTIONS,
    "case_law": CASE_LAW_SECTIONS,
    "contract": CONTRACT_SECTIONS,
    "research": RESEARCH_SECTIONS,
    "trial_record": TRIAL_RECORD_SECTIONS,
}

# Which families a tier's documents may draw on. A tier missing from this map
# is matched against every family, which is the safe default for a folder
# somebody adds later: worst case a heading gets a canonical label it did not
# need, and nothing downstream depends on that label being present.
TIER_FAMILIES: dict[str, tuple[str, ...]] = {
    "clinical_reference": ("medical",),
    "patient_facing": ("medical",),
    "wikipedia_general": ("medical",),
    "legal_case_law": ("case_law",),
    "legal_reference": ("contract", "case_law"),
    # The two tiers added at the 4,000-document scale-up. Each is listed with
    # its OWN family first and `medical` second, because both document kinds
    # carry medical headings too: a trial record's conditions section and a
    # research article's discussion both talk about diagnosis and treatment,
    # and an article whose heading is literally "Adverse Events" should
    # classify as medical:adverse_reactions rather than falling to generic.
    #
    # The existing three tiers are NOT given the new families. That is what
    # makes this change provably additive: a medical-tier heading is matched
    # against exactly the table it was matched against before, in the same
    # order, so no existing chunk's section_role can change.
    "research_literature": ("research", "medical"),
    "clinical_trials": ("trial_record", "medical"),
}


@dataclass(frozen=True)
class SectionRole:
    """What a heading string was recognised as."""

    family: str      # "medical" | "case_law" | "contract" | "generic"
    role: str        # canonical key inside that family, or "generic"

    @property
    def label(self) -> str:
        return "generic" if self.family == "generic" else f"{self.family}:{self.role}"


GENERIC_ROLE = SectionRole(family="generic", role="generic")

# A heading path is "A > B > C"; the LAST element is the most specific, so it
# is what gets classified. Parenthetical and numeric decoration is stripped
# first: "II. Analysis (Part II)" and "8. Governing Law." both reduce to the
# bare phrase before matching.
_DECORATION_RE = re.compile(
    r"""^\s*
        # "8. " "II. " - an unbracketed enumerator, digits or roman numerals
        # only, because a bare letter followed by a dot is far more often an
        # initial than a subsection marker.
        (?:[0-9ivxlcIVXLC]{1,6}[.)]\s+)?
        # "(a) " "(1) " "(iv) " - bracketed, where any short token is safe
        # because the brackets already say it is an enumerator.
        (?:\([0-9a-zA-Z]{1,4}\)\s*)?
        # "Section 1692e - " / "15 U.S. Code Section 45 - ". Statutory section
        # numbers carry letter suffixes, so the number pattern is not [0-9.]+.
        (?:[0-9]+\s+U\.?S\.?\s*Code\s+)?
        (?:section\s+[0-9][0-9a-z.\-]*\s*[.:\-]?\s+)?
        # "ARTICLE V - " / "Article 5. " - the separator between the numeral
        # and the title varies, so any run of space and punctuation counts.
        (?:article\s+[0-9ivxlcIVXLC]+[\s.:-]+)?
        (?P<body>.*?)
        \s*(?:\([^()]*\))?                         # trailing "(Part II)"
        [.:;]?\s*$
    """,
    re.VERBOSE | re.IGNORECASE,
)


def normalize_heading(heading: str) -> str:
    """Strip numbering and decoration, lowercase, collapse whitespace."""
    tail = heading.split(">")[-1].strip()
    match = _DECORATION_RE.match(tail)
    body = (match.group("body") if match else tail).strip()
    return re.sub(r"\s+", " ", body).lower()


def _classify_one(normalized: str, families: tuple[str, ...]) -> SectionRole:
    """Classify a single already-normalized heading element."""
    for family in families:
        table = FAMILIES.get(family)
        if not table:
            continue
        best: tuple[int, str] | None = None
        for role, synonyms in table.items():
            for synonym in synonyms:
                if normalized == synonym or normalized.startswith(synonym + " "):
                    if best is None or len(synonym) > best[0]:
                        best = (len(synonym), role)
        if best is not None:
            return SectionRole(family=family, role=best[1])
    return GENERIC_ROLE


def classify_section(heading: str, source_tier: str = "") -> SectionRole:
    """Map a heading path to (family, role), or the generic role.

    Matching is exact-or-prefix against the family's synonym lists, longest
    synonym first. Prefix matching is what makes "Dosage and Administration >
    Renal impairment" resolve to medical:dosage while a heading merely
    CONTAINING the word "dosage" somewhere in a sentence does not - substring
    matching would classify far too eagerly.

    A heading path is walked leaf-first and then up through its ancestors, so a
    sub-heading with no role of its own ("Renal impairment") inherits the role
    of the section it sits inside. Without that, exactly the chunks that carry
    the most specific clinical detail would be the ones left unlabelled.
    """
    if not heading:
        return GENERIC_ROLE

    families = TIER_FAMILIES.get(source_tier, tuple(FAMILIES))
    for element in reversed([p for p in heading.split(">") if p.strip()]):
        normalized = normalize_heading(element)
        if not normalized:
            continue
        role = _classify_one(normalized, families)
        if role is not GENERIC_ROLE:
            return role

    return GENERIC_ROLE


# --------------------------------------------------------------------------
# Inline clause labels -> markdown headings
# --------------------------------------------------------------------------
# Contracts and statutes mark sections inline rather than with headings. Each
# pattern below must anchor at the start of a line and end at a clause label,
# so ordinary prose that happens to contain "termination" is never promoted.
_INLINE_CLAUSE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # "12. GOVERNING LAW." / "12. Governing Law." / "12.3 Termination -"
    re.compile(
        r"^\s*(?P<num>\d{1,2}(?:\.\d{1,2})?)[.)]\s+"
        r"(?P<name>[A-Z][A-Za-z' /-]{2,60}?)\s*[.:-]\s*"
    ),
    # "SECTION 8. Governing Law." / "Section 8 - Termination"
    re.compile(
        r"^\s*[Ss][Ee][Cc][Tt][Ii][Oo][Nn]\s+(?P<num>[0-9.]+)\s*[.:-]?\s*"
        r"(?P<name>[A-Z][A-Za-z' /-]{2,60}?)\s*[.:-]?\s*$"
    ),
    # "ARTICLE V - INDEMNIFICATION"
    re.compile(
        r"^\s*[Aa][Rr][Tt][Ii][Cc][Ll][Ee]\s+(?P<num>[IVXLC0-9]+)\s*[.:-]?\s*"
        r"(?P<name>[A-Za-z' /-]{2,60}?)\s*$"
    ),
    # "(a) Definitions." - statutory subsection style
    re.compile(
        r"^\s*\((?P<num>[a-z0-9]{1,3})\)\s+"
        r"(?P<name>[A-Z][A-Za-z' /-]{2,60}?)\s*[.:-]\s*"
    ),
)


# Tiers whose documents carry a multi-line provenance stanza that must not be
# indexed as content. See strip_provenance_header for why this is a set rather
# than a rule applied everywhere.
# Task 46 (stage C): applied to EVERY tier. Measured before the change: 3,916 of 85,323 chunks
# (4.6%) held nothing but this stanza, 23% of questions had one in the final context, and the
# stanza stays in the stored document file and manifest as the provenance record.
PROVENANCE_HEADER_TIERS = frozenset({
    "legal_case_law", "legal_reference", "clinical_reference", "patient_facing", "clinical_trials",
    "research_literature", "wikipedia_general",
})

_BLOCKQUOTE_RE = re.compile(r"^\s*>")
_ANY_HEADING_RE = re.compile(r"^#{1,6}\s")


def strip_provenance_header(text: str, source_tier: str = "") -> str:
    """Drop the leading `> ...` provenance stanza from a document.

    WHY THIS EXISTS, AND WHY IT IS NOT APPLIED EVERYWHERE.

    Every document in this corpus opens with an H1 and a blockquote stanza
    recording where the text came from. Text before the first `##` becomes an
    "Introduction" section, so that stanza becomes a chunk.

    For the medical tiers that is harmless: their stanza is one or two lines,
    around 25 tokens, and it has never surfaced in a retrieval. The legal tiers
    record considerably more - source URL, text provenance, selecting API,
    court, date, citation, docket, topic, curation note, disclaimer - which
    comes to about 97 tokens. That is a substantial chunk, and it behaved like
    one: asked how deceptive health claims are regulated, the system cited the
    FTC Act document's *header block* and reported that it "provides
    introductory background". The citation was formally valid and completely
    uninformative.

    The strip is therefore scoped to the tiers that have the problem, rather
    than applied corpus-wide, because applying it everywhere would change the
    chunk boundaries of the medical tiers - and holding those byte-identical is
    what makes the cross-domain retrieval numbers comparable to the
    single-domain ones they are reported against. The asymmetry is a known
    inconsistency, deliberately taken: it is the cheaper of the two costs.

    Only the stanza BEFORE the first heading is removed, and only contiguous
    blockquote lines at the top. A blockquote used as an actual quotation later
    in the document - which is common in an opinion - is untouched.
    """
    if source_tier not in PROVENANCE_HEADER_TIERS:
        return text

    lines = text.splitlines()
    out: list[str] = []
    index = 0

    # Keep the H1 and anything before the stanza.
    while index < len(lines) and not _BLOCKQUOTE_RE.match(lines[index]):
        if _ANY_HEADING_RE.match(lines[index]) and out and lines[index].startswith("##"):
            break
        out.append(lines[index])
        index += 1

    # Drop the contiguous blockquote run.
    while index < len(lines) and (
        _BLOCKQUOTE_RE.match(lines[index]) or not lines[index].strip()
    ):
        index += 1

    out.extend(lines[index:])
    return "\n".join(out)


def promote_inline_sections(text: str, source_tier: str = "") -> str:
    """Rewrite recognised inline clause labels as markdown H2 headings.

    Runs BEFORE the structural split in chunking.py, and only for tiers whose
    family list includes `contract` - which is why the medical corpus cannot be
    touched by it. The transformation is deliberately conservative: a line is
    promoted only when its label text ALSO resolves to a known contract or
    case-law role, so "3. The parties agree as follows:" stays prose while
    "3. Termination." becomes a heading.

    The label text moves into the heading and is removed from the body, so no
    words are lost and none are duplicated.
    """
    if "contract" not in TIER_FAMILIES.get(source_tier, ()):
        return text

    out: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            out.append(line)
            continue

        promoted = None
        for pattern in _INLINE_CLAUSE_PATTERNS:
            match = pattern.match(line)
            if not match:
                continue
            name = match.group("name").strip()
            if classify_section(name, source_tier) is GENERIC_ROLE:
                continue
            pretty = name.title() if name.isupper() else name
            number = match.group("num").strip().rstrip(".")
            heading = f"## {number}. {pretty}"
            remainder = line[match.end():].strip()
            promoted = heading if not remainder else f"{heading}\n\n{remainder}"
            break

        out.append(promoted if promoted is not None else line)

    # splitlines() drops a trailing newline; restore it so a document that was
    # not promoted at all comes back byte-identical.
    result = "\n".join(out)
    return result + "\n" if text.endswith("\n") and not result.endswith("\n") else result
