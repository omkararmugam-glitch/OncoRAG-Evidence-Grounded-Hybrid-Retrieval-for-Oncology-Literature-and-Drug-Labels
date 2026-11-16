"""
DailyMed Structured Product Labeling (HL7 v3 SPL XML) -> clean markdown.

This is the tier the project started from - hand-written drug labels - replaced
by the real thing. An FDA label is the most structured document in the corpus
and also the one where getting the structure wrong is most dangerous: a chunk
that merges the tail of "Contraindications" into the head of "Dosage and
Administration" is precisely the failure section-aware chunking exists to stop.

HOW SPL IS SHAPED, AND WHAT THAT FORCES
---------------------------------------
An SPL document is a tree of <section> elements. Each carries an LOINC <code>
whose displayName is the canonical label section ("INDICATIONS & USAGE
SECTION", "CONTRAINDICATIONS SECTION"), and a <title> which is the publisher's
own wording ("1 INDICATIONS AND USAGE"). Sub-sections - "1.1 Adjuvant Breast
Cancer", "2.3 Recommended Dosage" - are coded "SPL UNCLASSIFIED SECTION",
i.e. the code says nothing and only the position in the tree tells you what
they belong to.

That shape drives three decisions:

1. HEADINGS COME FROM THE LOINC CODE, NOT THE TITLE. "1 INDICATIONS AND USAGE"
   and "INDICATIONS AND USAGE" and "INDICATIONS" are the same section with
   three publishers' numbering conventions; the code is the same for all three.
   The canonical heading is written out, so section_patterns.py classifies it
   identically no matter whose label it came from, and the publisher's own
   wording is preserved underneath as a bold run-in.

2. ONLY THE CLINICAL SECTIONS ARE KEPT. An SPL also carries packaging tables,
   NDC code lists, "HOW SUPPLIED/STORAGE AND HANDLING" inventory detail,
   ingredient tables, and the full carton-and-container label artwork text.
   Those are a large majority of the bytes and none of the answerable content.

3. TABLES ARE DROPPED, NOT FLATTENED. A dose-modification table flattened to
   prose becomes a run of numbers with no row/column structure - which reads
   like a dosage statement and is not one. Dropping it loses information; it is
   recorded in the limitations. Flattening it would have invented information.

Only ONCOLOGY labels are fetched (see scripts/fetch_dailymed.py); this module
does not decide that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

_V3 = "urn:hl7-org:v3"


class SPLParseError(ValueError):
    """The SPL is unusable. Caller logs and skips."""


# LOINC displayName -> the canonical markdown heading written out. The names on
# the right are exactly the strings MEDICAL_SECTIONS in section_patterns.py
# already recognises, so a real FDA label classifies into the same roles the
# hand-written v1 labels did.
_KEEP_SECTIONS: dict[str, str] = {
    "BOXED WARNING SECTION": "Boxed Warning",
    "INDICATIONS & USAGE SECTION": "Indications and Usage",
    "DOSAGE & ADMINISTRATION SECTION": "Dosage and Administration",
    "DOSAGE FORMS & STRENGTHS SECTION": "Dosage Forms and Strengths",
    "CONTRAINDICATIONS SECTION": "Contraindications",
    "WARNINGS AND PRECAUTIONS SECTION": "Warnings and Precautions",
    "WARNINGS SECTION": "Warnings",
    "PRECAUTIONS SECTION": "Precautions",
    "ADVERSE REACTIONS SECTION": "Adverse Reactions",
    "DRUG INTERACTIONS SECTION": "Drug Interactions",
    "USE IN SPECIFIC POPULATIONS SECTION": "Use in Specific Populations",
    "PREGNANCY SECTION": "Use in Specific Populations > Pregnancy",
    "NURSING MOTHERS SECTION": "Use in Specific Populations > Lactation",
    "PEDIATRIC USE SECTION": "Use in Specific Populations > Pediatric Use",
    "GERIATRIC USE SECTION": "Use in Specific Populations > Geriatric Use",
    "OVERDOSAGE SECTION": "Overdosage",
    "DESCRIPTION SECTION": "Description",
    "CLINICAL PHARMACOLOGY SECTION": "Clinical Pharmacology",
    "MECHANISM OF ACTION SECTION": "Clinical Pharmacology > Mechanism of Action",
    "PHARMACODYNAMICS SECTION": "Clinical Pharmacology > Pharmacodynamics",
    "PHARMACOKINETICS SECTION": "Clinical Pharmacology > Pharmacokinetics",
    "CLINICAL STUDIES SECTION": "Clinical Studies",
    "NONCLINICAL TOXICOLOGY SECTION": "Nonclinical Toxicology",
    "CARCINOGENESIS & MUTAGENESIS & IMPAIRMENT OF FERTILITY SECTION":
        "Nonclinical Toxicology > Carcinogenesis, Mutagenesis, Impairment of Fertility",
    "DRUG ABUSE AND DEPENDENCE SECTION": "Drug Abuse and Dependence",
    "PATIENT MEDICATION INFORMATION SECTION": "Patient Counseling Information",
    "INFORMATION FOR PATIENTS SECTION": "Patient Counseling Information",
    "SPL PATIENT PACKAGE INSERT SECTION": "Patient Counseling Information",
    "RECENT MAJOR CHANGES SECTION": "",          # recognised, deliberately dropped
    "HOW SUPPLIED SECTION": "",
    "STORAGE AND HANDLING SECTION": "",
    "PACKAGE LABEL.PRINCIPAL DISPLAY PANEL": "",
    "SPL PRODUCT DATA ELEMENTS SECTION": "",
    "INGREDIENTS AND APPEARANCE SECTION": "",
    "REFERENCES SECTION": "",
    "INSTRUCTIONS FOR USE SECTION": "",
    "SPL MEDGUIDE SECTION": "",
}

# Order sections are written in, so every label reads the same way regardless of
# the order the publisher used.
_SECTION_ORDER: tuple[str, ...] = (
    "Boxed Warning",
    "Indications and Usage",
    "Dosage and Administration",
    "Dosage Forms and Strengths",
    "Contraindications",
    "Warnings and Precautions",
    "Warnings",
    "Precautions",
    "Adverse Reactions",
    "Drug Interactions",
    "Use in Specific Populations",
    "Use in Specific Populations > Pregnancy",
    "Use in Specific Populations > Lactation",
    "Use in Specific Populations > Pediatric Use",
    "Use in Specific Populations > Geriatric Use",
    "Overdosage",
    "Description",
    "Clinical Pharmacology",
    "Clinical Pharmacology > Mechanism of Action",
    "Clinical Pharmacology > Pharmacodynamics",
    "Clinical Pharmacology > Pharmacokinetics",
    "Clinical Studies",
    "Nonclinical Toxicology",
    "Nonclinical Toxicology > Carcinogenesis, Mutagenesis, Impairment of Fertility",
    "Drug Abuse and Dependence",
    "Patient Counseling Information",
)

_DROP_TAGS = frozenset({"table", "thead", "tbody", "tr", "td", "th", "col",
                        "colgroup", "caption", "footnote", "renderMultiMedia",
                        "observationMedia", "linkHtml"})

_WS_RE = re.compile(r"\s+")
# Paragraph and list-item boundaries are marked with a sentinel rather than a
# newline, because the SOURCE text is full of incidental newlines: an SPL writes
# "HERCESSI\n<sup>TM</sup>" routinely, and treating those as line breaks splits
# words across lines ("HERCESSI" / "TM. Discontinue"). So all raw whitespace -
# newlines included - collapses to a single space, and only the sentinel
# becomes a real break.
_PARA = "\x00P\x00"
# "(1.1)" / "[see Warnings and Precautions (5.2)]" cross-references: the text is
# a pointer to another part of the same label and reads as noise in a chunk.
_XREF_RE = re.compile(r"\[\s*see[^\]]{0,120}\]", re.IGNORECASE)
# Brackets left holding nothing once a cross-reference or a dropped
# `<linkHtml>` subtree is gone: "FSH ()", "concentrations ( )". The
# section-reference pattern below cannot see these, because it requires digits
# inside the bracket and these have nothing inside at all.
_EMPTY_BRACKETS_RE = re.compile(r"[(\[]\s*[,;:\-\u2013\u2014]*\s*[)\]]")
# Two separators that ended up adjacent because what sat between them was
# removed: "concentrations,, which".
_DOUBLED_SEPARATOR_RE = re.compile(r"([,;:])\s*(?:\1\s*)+")
_SECTION_REF_RE = re.compile(r"\(\s*\d+(?:\.\d+)*\s*\)")
# What precedes a superscript digit that is an EXPONENT: `mg/m`, `1.73 m`, `mm`,
# `cm`, `dm`, `km` (area and volume units). See the branch in `_flatten`.
_UNIT_BEFORE_SCRIPT_RE = re.compile(r"(?:/\s*m|(?<![A-Za-z])m|(?<![A-Za-z])mm|(?<![A-Za-z])cm|(?<![A-Za-z])dm|(?<![A-Za-z])km)$")


@dataclass
class DrugLabel:
    """One cleaned FDA label."""

    set_id: str
    title: str
    generic_names: tuple[str, ...]
    brand_name: str
    labeler: str
    effective_date: str
    version: str
    sections: list[tuple[str, str]] = field(default_factory=list)

    def word_count(self) -> int:
        return sum(len(body.split()) for _, body in self.sections)


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _flatten(element: ET.Element) -> str:
    """Element to prose, dropping tables and media subtrees.

    Paragraph and list-item boundaries become the _PARA sentinel so that a run
    of bulleted warnings does not arrive as one unreadable sentence, while the
    incidental newlines in the source markup do not become breaks.
    """
    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        for child in node:
            name = _localname(child.tag)
            if name in _DROP_TAGS:
                if child.tail:
                    parts.append(child.tail)
                continue
            # A trademark superscript is markup, not a word. Kept, it both
            # litters the prose and glues itself to the following word, because
            # the source writes "HERCESSI<sup>TM</sup>treatment".
            #
            # It is replaced by a SPACE rather than deleted. Deleting it joins
            # the two words either side into "HERCESSItreatment" whenever the
            # source has no whitespace of its own around the tag - which it
            # often does not, since the superscript was the visual separator.
            if name == "sup" and (child.text or "").strip().upper() in (
                "TM", "SM", "(R)", "R", "C", "®", "™"
            ) and len(list(child)) == 0:
                parts.append(" ")
                if child.tail:
                    parts.append(child.tail)
                continue
            # An exponent or subscript digit written `m<sup>2</sup>` or
            # `10<sup>9</sup>/L`. The SPL source pretty-prints its XML, so there is
            # often a newline and indentation between the unit and the tag, which
            # the whitespace collapse below turned into `mg/m 2` and `10 9/L` -
            # a number that reads as 109, and a unit that no search or check
            # matches. The whitespace BEFORE the tag is removed when what precedes
            # it is a unit of length or the base 10, and a space is put AFTER it
            # when the tail starts with a letter, so `m<sup>2</sup>orally` does not
            # fuse into `m2orally`. Footnote markers (`procedures.<sup>1</sup>`)
            # are not touched: nothing before them is a unit.
            if name in ("sup", "sub") and len(list(child)) == 0 and re.fullmatch(
                r"\s*[0-9+\-−]{1,3}\s*", child.text or ""
            ):
                before = "".join(parts).rstrip()
                is_ten = re.search(r"(?<![\d.,])10$", before)
                if is_ten or _UNIT_BEFORE_SCRIPT_RE.search(before):
                    while parts and parts[-1] != _PARA and not parts[-1].strip():
                        parts.pop()
                    if parts and parts[-1] != _PARA:
                        parts[-1] = parts[-1].rstrip()
                    digit = (child.text or "").strip()
                    parts.append(("^" + digit) if is_ten else digit)
                    tail = child.tail or ""
                    if tail[:1].isalpha():
                        parts.append(" ")
                    if tail:
                        parts.append(tail)
                    continue
            # A line break is whitespace. Contributing nothing fused the text
            # either side of it into one token - "laboratory abnormalities" +
            # "Grading is based on" became "abnormalitiesGrading", a word that
            # matches nothing and takes "abnormalities" out of the chunk's
            # posting list with it.
            if name == "br":
                parts.append(" ")
                if child.tail:
                    parts.append(child.tail)
                continue
            if name in ("paragraph", "item", "list", "caption"):
                parts.append(_PARA)
            if child.text:
                parts.append(child.text)
            walk(child)
            if name in ("paragraph", "item"):
                parts.append(_PARA)
            if child.tail:
                parts.append(child.tail)

    if element.text:
        parts.append(element.text)
    walk(element)
    return "".join(parts)


def _strip_empty_brackets(text: str) -> str:
    """Remove bracket pairs holding nothing, repeatedly.

    Bounded rather than `while True`: every match shortens the string, so this
    terminates, and the bound says so without the reader having to prove it.
    One pass is not enough because removing an inner pair can expose an outer
    one.
    """
    for _ in range(5):
        stripped = _EMPTY_BRACKETS_RE.sub("", text)
        if stripped == text:
            return text
        text = stripped
    return text


def _clean(text: str) -> str:
    text = _XREF_RE.sub("", text)
    # `(see <linkHtml>Data</linkHtml>)`: the link subtree is dropped, which left
    # `(see)` - 500+ times in the corpus. Removed once the link text is gone.
    text = re.sub(r"[ \t]*\(\s*see\s*[,;]?\s*\)", "", text, flags=re.IGNORECASE)
    text = _SECTION_REF_RE.sub("", text)
    text = _strip_empty_brackets(text)
    text = _DOUBLED_SEPARATOR_RE.sub(r"\1 ", text)
    # Every real whitespace run - including newlines from the source markup -
    # becomes one space; only the sentinel survives as a break.
    text = _WS_RE.sub(" ", text)
    lines = [line.strip() for line in text.split(_PARA)]
    text = "\n".join(line for line in lines if line)
    # A period is stray punctuation only when no digit follows it. Without
    # the lookahead this turns the statistic "P = .03" into "P =.03" - a
    # form no journal prints, and one token where there were two.
    text = re.sub(r"[ \t]+([,;:%\)\]]|\.(?!\d))", r"\1", text)
    return text.strip()


def _section_code_name(section: ET.Element) -> str:
    code = section.find(f"{{{_V3}}}code")
    if code is None:
        return ""
    return (code.get("displayName") or "").strip().upper()


def _section_title(section: ET.Element) -> str:
    title = section.find(f"{{{_V3}}}title")
    if title is None:
        return ""
    return _clean(_flatten(title)).replace("\n", " ").strip()


def _section_body(section: ET.Element) -> str:
    """The section's own text, excluding nested <section> subtrees."""
    parts: list[str] = []
    for child in section:
        name = _localname(child.tag)
        if name in ("component", "section", "title", "code", "id",
                    "effectiveTime", "subject", "author", "excerpt"):
            continue
        parts.append(_flatten(child))
    return _clean("\n".join(parts))


def _normalise_subsection_title(title: str) -> str:
    """Tidy an uncoded sub-section's own title for use as a run-in heading.

    THE SECTION NUMBER IS KEPT. An FDA label cross-references itself by number
    ("see Dosage and Administration (2.3)"), and clinicians read and cite those
    numbers, so "2.3 Recommended Dosage" is a locator and not decoration. Only
    trailing punctuation and repeated whitespace are removed.

    This is the opposite of what the coded top-level headings do, where the
    publisher's numbering IS dropped ("1 INDICATIONS AND USAGE" becomes
    "Indications and Usage") - because there the canonical heading comes from
    the LOINC code so that every label classifies the same way regardless of
    whose numbering convention it uses.
    """
    return re.sub(r"\s+", " ", title).strip().rstrip(".:;")


def _walk_sections(
    node: ET.Element,
    collected: dict[str, list[str]],
    inherited: str = "",
) -> None:
    """Depth-first walk, assigning each coded section's text to its heading.

    An uncoded ("SPL UNCLASSIFIED") sub-section inherits the heading of the
    nearest coded ancestor, which is the only thing in the document that says
    what it is about. Its own title is kept as a bold run-in so "2.3
    Recommended Dosage" is still visible inside the Dosage chunk.
    """
    for component in node:
        if _localname(component.tag) not in ("component", "structuredBody"):
            continue
        for section in component:
            if _localname(section.tag) != "section":
                continue
            code_name = _section_code_name(section)
            heading = inherited
            run_in = ""
            if code_name in _KEEP_SECTIONS:
                mapped = _KEEP_SECTIONS[code_name]
                if not mapped:
                    continue          # recognised and deliberately dropped
                heading = mapped
            elif code_name and code_name != "SPL UNCLASSIFIED SECTION":
                continue              # a coded section this corpus does not index
            else:
                run_in = _normalise_subsection_title(_section_title(section))

            body = _section_body(section)
            if heading and body:
                text = f"**{run_in}.** {body}" if run_in else body
                collected.setdefault(heading, []).append(text)
            _walk_sections(section, collected, heading)


def parse_spl_xml(
    xml_bytes: bytes, set_id: str, preferred_title: str = ""
) -> DrugLabel:
    """Parse one DailyMed SPL document.

    `preferred_title` is the title from the DailyMed spls.json listing, and it
    is preferred for a measured reason: a modern SPL's own <title> element is
    the FDA "HIGHLIGHTS" preamble, so reading the title out of the document
    gives every such label the name "These highlights do not include all the
    information needed to use X safely and effectively..." - which is both
    useless as a title and, because the title is prefixed onto every chunk for
    indexing, 20 words of identical boilerplate on every chunk of every label.
    The listing title is the product name.
    """
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise SPLParseError(f"unparseable XML: {exc}") from exc

    raw_title = preferred_title.strip()
    if not raw_title:
        title_element = root.find(f"{{{_V3}}}title")
        raw_title = (
            _clean(_flatten(title_element)).replace("\n", " ")
            if title_element is not None else ""
        )
        # Guard the same failure for a label that has no listing title.
        if re.match(r"^\s*these highlights", raw_title, re.IGNORECASE):
            raw_title = ""

    generic: list[str] = []
    brand = ""
    for name in root.iter(f"{{{_V3}}}manufacturedProduct"):
        for child in name:
            if _localname(child.tag) in ("manufacturedMedicine", "manufacturedProduct"):
                name_element = child.find(f"{{{_V3}}}name")
                if name_element is not None and (name_element.text or "").strip():
                    brand = brand or name_element.text.strip()
                for ingredient in child.iter(f"{{{_V3}}}activeMoiety"):
                    moiety_name = ingredient.find(f"{{{_V3}}}name")
                    if moiety_name is not None and (moiety_name.text or "").strip():
                        value = moiety_name.text.strip()
                        if value.lower() not in [g.lower() for g in generic]:
                            generic.append(value)

    labeler = ""
    org = root.find(f"{{{_V3}}}author//{{{_V3}}}representedOrganization/{{{_V3}}}name")
    if org is not None and (org.text or "").strip():
        labeler = org.text.strip()

    effective = ""
    effective_element = root.find(f"{{{_V3}}}effectiveTime")
    if effective_element is not None:
        effective = (effective_element.get("value") or "").strip()
    version = ""
    version_element = root.find(f"{{{_V3}}}versionNumber")
    if version_element is not None:
        version = (version_element.get("value") or "").strip()

    body = root.find(f"{{{_V3}}}component/{{{_V3}}}structuredBody")
    if body is None:
        raise SPLParseError("no structuredBody")

    collected: dict[str, list[str]] = {}
    _walk_sections(body, collected)
    if not collected:
        raise SPLParseError("no indexable label sections")

    ordered: list[tuple[str, str]] = []
    for heading in _SECTION_ORDER:
        if heading in collected:
            ordered.append((heading, "\n\n".join(collected[heading]).strip()))
    for heading, blocks in collected.items():
        if heading not in _SECTION_ORDER:
            ordered.append((heading, "\n\n".join(blocks).strip()))

    if not raw_title:
        raw_title = brand or (generic[0] if generic else f"SPL {set_id}")

    return DrugLabel(
        set_id=set_id,
        title=_pretty_title(raw_title),
        generic_names=tuple(generic),
        brand_name=brand,
        labeler=labeler,
        effective_date=effective,
        version=version,
        sections=ordered,
    )


def _pretty_title(raw: str) -> str:
    """SPL titles are shouted and carry the dosage form and labeler.

    "HERCESSI (TRASTUZUMAB-STRF) INJECTION, POWDER, ... [ACCORD BIOPHARMA INC.]"
    becomes "Hercessi (trastuzumab-strf) Injection, Powder". The labeler is
    recorded in the provenance stanza instead, and the full original title stays
    available in the DailyMed record the Source line points at.
    """
    text = re.sub(r"\[[^\]]*\]\s*$", "", raw).strip()
    text = re.sub(r"\s+", " ", text)
    # Drop the repeated "NAME (ingredient) KIT" tail some labels carry twice.
    parts = re.split(r"\s{2,}", text)
    text = parts[0] if parts else text
    words = text.split(", ")
    if len(words) > 2:
        text = ", ".join(words[:2])
    if text.isupper() or sum(c.isupper() for c in text) > len(text) * 0.6:
        text = text.title()
        text = re.sub(r"\bIv\b", "IV", text)
    return text.strip(" ,;")[:160] or raw[:160]


def to_markdown_document(label: DrugLabel, max_words: int = 4000) -> str:
    """Render one FDA label as a corpus document."""
    from .corpus_fetch import provenance_header, truncate_words

    url = f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={label.set_id}"
    effective = label.effective_date
    if re.fullmatch(r"\d{8}", effective):
        effective = f"{effective[:4]}-{effective[4:6]}-{effective[6:]}"

    header_lines = [
        "FDA Structured Product Labeling (SPL) from DailyMed, U.S. National "
        "Library of Medicine. Public domain (U.S. Government work).",
    ]
    if label.generic_names:
        header_lines.append(f"Active moiety: {', '.join(label.generic_names[:6])}")
    if label.labeler:
        header_lines.append(f"Labeler: {label.labeler}")
    if effective:
        header_lines.append(
            f"Label effective date: {effective}"
            + (f" (SPL version {label.version})" if label.version else "")
        )
    header_lines.append(
        "Curated excerpt: clinical label sections only. Packaging tables, NDC "
        "code lists, how-supplied inventory, ingredient tables, carton artwork "
        "text and all tabular data removed."
    )
    header_lines.append(
        "This is what a drug label states. It is not a recommendation and not "
        "medical advice."
    )

    blocks = [f"## {heading}\n\n{body}" for heading, body in label.sections if body]
    body_text, truncated = truncate_words("\n\n".join(blocks), max_words)
    if truncated:
        header_lines.append(f"Trimmed to ~{max_words} words.")

    markdown = provenance_header(label.title, url, header_lines) + "\n" + body_text
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).rstrip() + "\n"
    # Removes the heading the word budget left with no body (a document that
    # ended on `## Description`), and any `[see]` the link removal left behind.
    from .corpus_repair import repair_markdown

    return repair_markdown(markdown)
