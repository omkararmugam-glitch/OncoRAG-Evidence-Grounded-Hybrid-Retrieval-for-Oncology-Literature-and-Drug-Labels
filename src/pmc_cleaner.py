"""
Europe PMC / PMC Open Access full text (JATS XML) -> clean markdown.

WHAT GETS INDEXED, AND WHY NOT THE REST
---------------------------------------
A research article is mostly not answerable prose. Of a typical 6,000-word
open-access oncology paper, a large fraction is reference list, figure
captions, table cells, author affiliations, funding statements, ethics
declarations and supplementary pointers. Indexed, those produce chunks that
retrieve well on surface words and answer nothing: a chunk of 40 author names
matches any query containing a name, and a reference list matches every disease
term in the field at once.

So the cleaner keeps:

    Abstract, Introduction/Background, Results, Discussion, Conclusions

and drops Methods/Materials, references, figures, tables, acknowledgements,
author lists, funding, competing interests, ethics statements and
supplementary material.

Dropping METHODS is a deliberate, reportable choice and not an oversight. The
section families in src/section_patterns.py still RECOGNISE a methods heading,
because structured abstracts carry "Methods:" as a sub-heading and those stay;
what is dropped is the standalone methods section of the body. The reason is
that a methods section answers "how was this measured", which is not a question
this corpus is built to answer, while contributing a large share of the
chunks - and chunk count is what drives retrieval load. The cost is real: a
question about a trial's randomisation procedure cannot be answered from this
tier. That is recorded in the limitations rather than hidden.

CITATION MARKERS ARE REMOVED. JATS marks them as <xref>, so "survival improved
[12,13]" arrives as "survival improved 1213" if the xref text is kept. They are
dropped subtree and all, which is also what the PDQ cleaner does.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

# Subtrees removed wholesale wherever they appear. Keeping any of these pollutes
# the prose: xref is a citation marker, label is "Figure 3", and table-wrap is a
# grid of numbers with no sentence structure.
_DROP_TAGS: frozenset[str] = frozenset({
    "xref", "fig", "fig-group", "table-wrap", "table-wrap-group", "table",
    "supplementary-material", "graphic", "inline-graphic", "media",
    "disp-formula", "inline-formula", "tex-math", "mml:math", "label",
    "ref-list", "ref", "ack", "fn", "fn-group", "author-notes",
    "contrib-group", "aff", "app-group", "app", "glossary", "notes",
    "funding-source", "award-group", "permissions", "history",
    "object-id",
})

# `ext-link` IS NOT ON THAT LIST, and must not go back on it.
#
# It was, and the consequence was silent deletion of content: JATS wraps
# dataset accessions, gene-database identifiers and trial registrations in
# `ext-link`, so "we analyzed the <ext-link>GSE113512</ext-link> dataset"
# arrived as "we analyzed the dataset". The sentence still reads, which is why
# nothing caught it - one article lost four GEO accessions this way.
#
# The element is RENDERED: its text is what a reader of the paper sees. So the
# text is kept and only the link itself is dropped, in the one case where the
# text carries no prose - a bare address printed as its own label.
_URL_LIKE_RE = re.compile(
    r"^(?:(?:https?|ftp)://|www\.|doi:\s*|10\.\d{4,}/)"
    r"|^[\w.-]+\.(?:com|org|net|edu|gov|io|ac\.[a-z]{2})(?:/|$)",
    re.IGNORECASE,
)
_INLINE_LINK_TAGS = frozenset({"ext-link", "uri"})

# Body sections dropped by TITLE. Matched on a normalized prefix, so
# "2. Materials and Methods" and "Methods and materials" both match.
_DROP_SECTION_PREFIXES: tuple[str, ...] = (
    "method", "material", "materials and method", "methods and material",
    "patients and method", "subjects and method", "experimental",
    "study design and method", "statistical analys", "statistical method",
    "data availability", "availability of data", "supplementary",
    "supporting information", "acknowledg", "author contribution",
    "contributions", "funding", "conflict of interest", "competing interest",
    "declaration", "ethic", "consent", "abbreviation", "reference",
    "disclosure", "institutional review", "informed consent",
    "patient consent", "orcid", "footnote", "appendix",
)

# Canonical heading a recognised body section is written out under. Everything
# else keeps its own title, which is what makes a paper's own structure
# visible in a citation.
_SECTION_CANONICAL: tuple[tuple[tuple[str, ...], str], ...] = (
    (("introduction", "background", "1. introduction"), "Introduction"),
    (("result", "findings"), "Results"),
    (("discussion",), "Discussion"),
    (("conclusion", "concluding remark", "summary and conclusion"), "Conclusions"),
    (("results and discussion", "result and discussion"), "Results and Discussion"),
)

_WS_RE = re.compile(r"[ \t ]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
# "survival improved ( 12 , 13 )" - brackets emptied by xref removal.
#
# Applied TO FIXED POINT by `_strip_empty_brackets`, not once. Removing the
# xref from "(GSE7696; [12])" leaves "(GSE7696; [])"; one pass takes the inner
# "[]" and exposes "( ; )", which a single pass cannot then reach. The indexed
# text carried "Murat (;)" because of exactly that.
_EMPTY_BRACKETS_RE = re.compile(r"[\(\[]\s*[,;:\s\-\u2013\u2014]*\s*[\)\]]")
# A period is stray punctuation only when no digit follows it. Without
# the lookahead this turns the statistic "P = .03" into "P =.03" - a
# form no journal prints, and one token where there were two.
# A run of separators left adjacent by marker removal: "rewiring.,," and
# "heterogeneity,,,". The first one is kept; the rest were only ever holding
# citations apart.
_DOUBLED_SEPARATOR_RE = re.compile(r"([.,;:])(?:[ \t]*[.,;:])+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,;:%\)\]]|\.(?!\d))")


@dataclass
class PMCArticle:
    """One cleaned open-access article."""

    pmcid: str
    title: str
    journal: str
    year: str
    doi: str
    license_string: str
    license_url: str
    abstract: str
    sections: list[tuple[str, str]] = field(default_factory=list)
    dropped_sections: list[str] = field(default_factory=list)

    def body_words(self) -> int:
        return len(self.abstract.split()) + sum(len(b.split()) for _, b in self.sections)


class PMCParseError(ValueError):
    """The XML is not a usable article. Caller logs and skips."""


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _text_of(element: ET.Element) -> str:
    """Flatten an element to prose, skipping the drop-listed subtrees."""
    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        for child in node:
            name = _localname(child.tag)
            if name in _DROP_TAGS:
                # The TAIL still belongs to the parent's sentence - "improved
                # [12] over baseline" must keep " over baseline".
                if child.tail:
                    parts.append(child.tail)
                continue
            if name in _INLINE_LINK_TAGS:
                shown = "".join(child.itertext()).strip()
                if _URL_LIKE_RE.match(shown):
                    # A bare address printed as its own label. Nothing is said
                    # by "http://ssbio.cau.ac.kr/software/logbb_pred/" that the
                    # surrounding sentence does not already say.
                    if child.tail:
                        parts.append(child.tail)
                    continue
                if child.text:
                    parts.append(child.text)
                walk(child)
                if child.tail:
                    parts.append(child.tail)
                continue
            if child.text:
                parts.append(child.text)
            walk(child)
            if child.tail:
                parts.append(child.tail)

    if element.text:
        parts.append(element.text)
    walk(element)
    return "".join(parts)


def _collapse_separators(match: re.Match[str]) -> str:
    """Keep the first separator in a run and drop the rest.

    The first is what the author's sentence ended with; the others were
    holding citation markers apart. Nothing is invented and nothing is
    upgraded - a comma does not become a period because the run had one.

    AN ELLIPSIS IS NOT A RUN. A match made only of periods is the
    source's own punctuation and is returned unchanged; collapsing it
    would rewrite text the source wrote.
    """
    run = match.group(0)
    # A spaced ellipsis (". . .") marks a truncated quotation and is also
    # the source's own, so whitespace is removed before the test.
    if set(re.sub(r"\s+", "", run)) == {"."}:
        return run
    return match.group(1)


def _strip_empty_brackets(text: str) -> str:
    """Remove bracket pairs left holding nothing, repeatedly.

    Each pass can expose another: "(GSE7696; [12])" with the citation gone is
    "(GSE7696; [])", and only after "[]" goes is "( ; )" visible. Bounded
    rather than `while True` - the pattern shortens the string every time it
    matches, so this terminates, and the bound says so without the reader
    having to prove it.
    """
    for _ in range(5):
        stripped = _EMPTY_BRACKETS_RE.sub("", text)
        if stripped == text:
            return text
        text = stripped
    return text


def _clean_prose(text: str) -> str:
    text = text.replace("‐", "-").replace("­", "")
    text = _WS_RE.sub(" ", text)
    text = _strip_empty_brackets(text)
    # Two separators left adjacent because the citation between them is gone:
    # "rewiring.,, Restoration of miR-126" and "heterogeneity,,, which".
    text = _DOUBLED_SEPARATOR_RE.sub(_collapse_separators, text)
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    # "(GSE16011;)" - the separator that joined an accession to the citation
    # that followed it. The citation is gone; the semicolon is not prose.
    text = re.sub(r"[\s,;:]+([\)\]])", r"\1", text)
    # A bracket emptied mid-sentence leaves a doubled space, and the pair
    # "word ," leaves a space before the comma; both are cosmetic, both are
    # visible to a reader of a citation.
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _normalize_title(title: str) -> str:
    """Lowercase, strip leading enumerators: "3.1. Results" -> "results"."""
    stripped = re.sub(r"^\s*[0-9]+(\.[0-9]+)*\.?\s*", "", title.strip())
    return re.sub(r"\s+", " ", stripped).lower().rstrip(":.")


def _should_drop(title: str) -> bool:
    normalized = _normalize_title(title)
    if not normalized:
        return False
    return any(normalized.startswith(prefix) for prefix in _DROP_SECTION_PREFIXES)


def _canonical_heading(title: str) -> str:
    normalized = _normalize_title(title)
    for prefixes, canonical in _SECTION_CANONICAL:
        if any(normalized == p or normalized.startswith(p) for p in prefixes):
            return canonical
    # Title-case a paper's own heading rather than inventing one.
    return re.sub(r"^\s*[0-9]+(\.[0-9]+)*\.?\s*", "", title.strip()).strip() or "Body"


def _paragraphs(section: ET.Element) -> list[str]:
    """Direct paragraph children of a section, cleaned."""
    out: list[str] = []
    for child in section:
        if _localname(child.tag) in ("p", "disp-quote", "statement"):
            prose = _clean_prose(_text_of(child))
            if len(prose.split()) >= 8:
                out.append(prose)
    return out


def _collect_section(
    section: ET.Element, dropped: list[str], depth: int = 0
) -> tuple[str, str] | None:
    """Flatten one <sec> (and its sub-sections) into (heading, body)."""
    title_element = None
    for child in section:
        if _localname(child.tag) == "title":
            title_element = child
            break
    raw_title = _clean_prose(_text_of(title_element)) if title_element is not None else ""

    if _should_drop(raw_title):
        dropped.append(raw_title or "(untitled)")
        return None

    blocks = _paragraphs(section)
    for child in section:
        if _localname(child.tag) != "sec":
            continue
        sub = _collect_section(child, dropped, depth + 1)
        if sub is None:
            continue
        sub_heading, sub_body = sub
        # Sub-sections become bold run-in headings rather than markdown
        # headings, so one body section stays one chunking unit and the
        # paper's own sub-structure is still visible in the text.
        blocks.append(f"**{sub_heading}.** {sub_body}" if sub_heading else sub_body)

    body = "\n\n".join(b for b in blocks if b).strip()
    if not body:
        return None
    return (_canonical_heading(raw_title) if depth == 0 else raw_title, body)


def _abstract_text(root: ET.Element) -> str:
    """The plain abstract, including structured sub-headings as run-ins."""
    for abstract in root.iter():
        if _localname(abstract.tag) != "abstract":
            continue
        kind = (abstract.get("abstract-type") or "").lower()
        if kind in ("graphical", "teaser", "video", "key-points", "author-highlights"):
            continue
        blocks: list[str] = []
        sub_sections = [c for c in abstract if _localname(c.tag) == "sec"]
        if sub_sections:
            for sub in sub_sections:
                title_element = next(
                    (c for c in sub if _localname(c.tag) == "title"), None
                )
                heading = (
                    _clean_prose(_text_of(title_element)).rstrip(":")
                    if title_element is not None else ""
                )
                body = " ".join(_paragraphs(sub))
                if body:
                    blocks.append(f"**{heading}.** {body}" if heading else body)
        else:
            blocks.extend(_paragraphs(abstract))
        text = "\n\n".join(blocks).strip()
        if text:
            return text
    return ""


def _first_text(root: ET.Element, path: str) -> str:
    element = root.find(path)
    return _clean_prose(_text_of(element)) if element is not None else ""


def parse_fulltext_xml(xml_bytes: bytes, pmcid: str) -> PMCArticle:
    """Parse one Europe PMC fullTextXML response.

    Raises PMCParseError on anything the caller should skip: unparseable XML,
    a response that is an error document rather than an article, or an article
    with no abstract and no usable body.
    """
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise PMCParseError(f"unparseable XML: {exc}") from exc

    if _localname(root.tag) not in ("article", "pmc-articleset"):
        raise PMCParseError(f"not an article document (root <{_localname(root.tag)}>)")
    if _localname(root.tag) == "pmc-articleset":
        found = next((c for c in root if _localname(c.tag) == "article"), None)
        if found is None:
            raise PMCParseError("articleset with no article")
        root = found

    title = _first_text(root, ".//{*}article-meta/{*}title-group/{*}article-title")
    journal = _first_text(root, ".//{*}journal-meta//{*}journal-title")
    year = _first_text(root, ".//{*}article-meta/{*}pub-date/{*}year")
    doi = ""
    for article_id in root.findall(".//{*}article-meta/{*}article-id"):
        if (article_id.get("pub-id-type") or "").lower() == "doi":
            doi = (article_id.text or "").strip()

    license_url, license_text = "", ""
    for permissions in root.iter():
        if _localname(permissions.tag) != "permissions":
            continue
        for child in permissions:
            if _localname(child.tag) == "license":
                for key, value in child.attrib.items():
                    if _localname(key) in ("href", "license_ref") and value:
                        license_url = value
                license_ref = next(
                    (g for g in child.iter() if _localname(g.tag) == "license_ref"), None
                )
                if license_ref is not None and (license_ref.text or "").strip():
                    license_url = license_url or license_ref.text.strip()
                license_text = _clean_prose(_text_of(child))[:400]
        break

    abstract = _abstract_text(root)

    body = next((c for c in root if _localname(c.tag) == "body"), None)
    sections: list[tuple[str, str]] = []
    dropped: list[str] = []
    if body is not None:
        top_sections = [c for c in body if _localname(c.tag) == "sec"]
        if top_sections:
            for section in top_sections:
                collected = _collect_section(section, dropped)
                if collected:
                    sections.append(collected)
        else:
            # Some publishers deliver an unsectioned body. Keep it as one
            # block rather than dropping the paper.
            loose = "\n\n".join(_paragraphs(body))
            if loose:
                sections.append(("Body", loose))

    if not abstract and not sections:
        raise PMCParseError("no abstract and no indexable body sections")

    return PMCArticle(
        pmcid=pmcid, title=title or f"PMC article {pmcid}", journal=journal,
        year=year, doi=doi, license_string=license_text, license_url=license_url,
        abstract=abstract, sections=sections, dropped_sections=dropped,
    )


def to_markdown_document(
    article: PMCArticle,
    license_label: str,
    max_words: int = 3200,
) -> str:
    """Render the cleaned article as one corpus document.

    `license_label` is the licence string Europe PMC reported for the record
    (e.g. "cc by"), which is what the licence filter was applied to; the
    licence URL found inside the XML is recorded alongside it when present.
    """
    from .corpus_fetch import provenance_header, truncate_words

    url = f"https://europepmc.org/article/PMC/{article.pmcid}"
    header_lines = [
        "Open-access research article, full text from Europe PMC / PMC OA.",
        f"License: {license_label}"
        + (f" ({article.license_url})" if article.license_url else ""),
        f"Journal: {article.journal or 'not stated'}"
        + (f"; published {article.year}" if article.year else ""),
    ]
    if article.doi:
        header_lines.append(f"DOI: {article.doi}")
    header_lines.append(
        "Curated excerpt: abstract, introduction, results, discussion and "
        "conclusions only. Methods, references, figures, tables, "
        "acknowledgements, author lists and funding statements removed."
    )
    header_lines.append(
        "Research findings, not clinical guidance. Not medical advice."
    )

    blocks: list[str] = []
    if article.abstract:
        blocks.append("## Abstract\n\n" + article.abstract)
    for heading, body in article.sections:
        blocks.append(f"## {heading}\n\n{body}")

    body_text, truncated = truncate_words("\n\n".join(blocks), max_words)
    if truncated:
        header_lines.append(f"Trimmed to ~{max_words} words.")

    markdown = provenance_header(article.title, url, header_lines) + "\n" + body_text
    markdown = _MULTI_NEWLINE_RE.sub("\n\n", markdown).rstrip() + "\n"
    # Journal footer sections (Publisher's note, Generative AI statement) and any
    # heading left with no body: see src/corpus_repair.py.
    from .corpus_repair import repair_markdown

    return repair_markdown(markdown)
