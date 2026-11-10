"""
Raw-source fidelity: does the cleaned document still say what the source said?

WHY THIS MODULE EXISTS
----------------------
Every other guard in this project checks the pipeline from the index onwards.
Nothing checked the step before it. A cleaner is a lossy transform by design -
it drops reference lists, figure captions, navigation, tables and whole
sections - and its failure mode is not a crash but a sentence that still reads
as English prose while meaning something else:

    raw      ... we analyzed the <ext-link>GSE113512</ext-link> dataset
                 [<xref>28</xref>], which focuses on intratumoral heterogeneity.
    cleaned  ... we analyzed the dataset, which focuses on intratumoral
                 heterogeneity.

The accession was deleted because `ext-link` was on the drop list, and the
sentence now refers to an unnamed dataset. No retrieval metric can see that:
the chunk still matches, still cites, still reads well.

HOW THE COMPARISON WORKS, AND WHY IT IS PARAGRAPH-ALIGNED
---------------------------------------------------------
The obvious comparison - all raw words against all cleaned words - cannot work
here, because every cleaner trims to a word budget ("water-filled to ~2,500
words", "trimmed to ~3,200 words"). A whole-document diff reports that
documented truncation as loss and buries the real defects under it.

So each cleaned paragraph is aligned to its raw paragraph by token overlap, and
words are compared only WITHIN an aligned pair. Raw paragraphs that no cleaned
paragraph matches are truncation or a dropped section - counted, reported, and
not treated as damage. This is what makes the "unexplained" number small enough
to read: it is loss inside a paragraph the cleaner did carry through, which is
the only place a cleaner can quietly change meaning.

WHAT THIS MODULE DOES NOT DO
----------------------------
It never modifies a document and never "corrects" source text. A British
spelling, an unusual gene symbol, a dose written with a thin space: all of that
is the source's, is reported as present, and is left alone. The only thing
asserted here is that the cleaned text is a faithful subset of the raw, plus
the scaffolding each cleaner documents itself as adding.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable
from xml.etree import ElementTree as ET

from .config import CONFIG

CACHE_ROOT = CONFIG.project_root / "data" / "cache"
DOCUMENTS_ROOT = CONFIG.project_root / "data" / "documents"

TIER_SOURCES: dict[str, tuple[str, ...]] = {
    "patient_facing": ("pdq", "medlineplus"),
    "clinical_reference": ("pdq", "dailymed"),
    "research_literature": ("europepmc",),
    "clinical_trials": ("clinicaltrials",),
    "wikipedia_general": ("wikipedia",),
}


# --------------------------------------------------------------------------
# Tokenisation
# --------------------------------------------------------------------------
# Three tokenisers, because the three checks ask different questions.
#
# `words` is for the preservation check: alphabetic words, lowercased, because
# case is not evidence of damage in running prose.
#
# `codes` is for gene symbols, accessions and variant names - a token mixing
# letters and digits, or a short all-caps run. Compared CASE-SENSITIVELY:
# `HER2` and `her2` are not the same claim.
#
# `quantities` is for numbers that carry meaning. A bare "2" in "Figure 2" is
# noise; "50 Gy", "0.29", "p < 0.001" and "12-15 months" are what an answer
# turns on, so they are matched as units rather than as digits.
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]*[A-Za-z]|[A-Za-z]")
_CODE_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z]*\d+[A-Za-z\d]*|[A-Z]{2,8}\d*|[A-Z]+-\d+)\b"
)
_UNIT = (
    r"mg/m2|mg/m²|mg/kg|mcg/kg|mg|mcg|µg|ug|ng|g|kg|mL|ml|L|"
    r"Gy|cGy|IU|mmol|mol|nM|µM|uM|mm|cm|"
    r"months?|weeks?|days?|years?|cycles?|fractions?|hours?"
)
_QUANTITY_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*%"
    r"|[pP]\s*[<>=≤≥]{1,2}\s*0?\.\d+"
    r"|\d+(?:\.\d+)?\s*(?:[-‐-―−]|to)\s*\d+(?:\.\d+)?"
    rf"|\d+(?:\.\d+)?\s*(?:{_UNIT})\b"
    r"|\d+\.\d+",
)


# The only characters this module folds, and why each one is safe.
#
# U+2010 HYPHEN and U+2011 NON-BREAKING HYPHEN are visually identical to ASCII
# U+002D and carry the same meaning; JATS uses them and the PMC cleaner
# documents replacing them, so leaving them unfolded made 78 documents report
# "follow-up" as a word the cleaner invented.
# U+00AD SOFT HYPHEN is a zero-width line-break hint that renders as nothing.
#
# NOTHING ELSE IS FOLDED. No NFKC, no case folding on codes, no unit
# rewriting: "m\u00b2" stays "m\u00b2" and "\u2265" stays "\u2265", because
# those substitutions change what a dose or a threshold says.
_FOLD = {
    "\u2010": "-",
    "\u2011": "-",
    "\u00ad": "",
}


def fold_hyphens(text: str) -> str:
    for source, target in _FOLD.items():
        text = text.replace(source, target)
    return text


def words(text: str) -> list[str]:
    return [m.group(0).lower() for m in _WORD_RE.finditer(fold_hyphens(text))]


def codes(text: str) -> list[str]:
    return [m.group(0) for m in _CODE_RE.finditer(fold_hyphens(text))]


def quantities(text: str) -> list[str]:
    return [re.sub(r"\s+", " ", m.group(0).strip()) for m in _QUANTITY_RE.finditer(text)]


# --------------------------------------------------------------------------
# The cleaned document
# --------------------------------------------------------------------------
@dataclass
class CleanedDocument:
    """A document on disk, split into the parts a fidelity check treats
    differently.

    The `>` provenance block and the `##` headings are written BY the cleaner
    and cannot be expected in the raw source. `paragraphs` is the part that
    must be a faithful subset of it. Separating them is what lets the
    preservation check run without an allowlist of phrases the cleaner is
    permitted to invent - the usual way this kind of check gets neutered.
    """

    path: Path
    tier: str
    title: str
    provenance: list[str]
    headings: list[str]
    paragraphs: list[str]
    source_url: str

    @property
    def name(self) -> str:
        return f"{self.tier}/{self.path.name}"

    @property
    def prose(self) -> str:
        return "\n\n".join(self.paragraphs)


def load_cleaned(path: Path) -> CleanedDocument:
    text = path.read_text(encoding="utf-8")
    title = ""
    provenance: list[str] = []
    headings: list[str] = []
    paragraphs: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("> "):
            provenance.append(stripped[2:])
        elif stripped.startswith("# ") and not title:
            title = stripped[2:]
        elif stripped.startswith("#"):
            headings.append(stripped.lstrip("#").strip())
        elif stripped:
            # Bold markers mark a source sub-heading the cleaner promoted; the
            # words inside them are the source's own.
            paragraphs.append(stripped.replace("**", ""))
    source_url = ""
    for entry in provenance:
        if entry.lower().startswith("source:"):
            source_url = entry.split(":", 1)[1].strip()
            break
    return CleanedDocument(
        path=path, tier=path.parent.name, title=title, provenance=provenance,
        headings=headings, paragraphs=paragraphs, source_url=source_url,
    )


def cleaned_documents(tiers: Iterable[str] | None = None) -> list[Path]:
    wanted = tuple(tiers) if tiers else tuple(TIER_SOURCES)
    out: list[Path] = []
    for tier in wanted:
        directory = DOCUMENTS_ROOT / tier
        if directory.exists():
            out.extend(sorted(directory.glob("*.md")))
    return out


# --------------------------------------------------------------------------
# Finding the raw bytes
# --------------------------------------------------------------------------
@dataclass
class RawDocument:
    source: str
    key: str
    payload: bytes
    path: Path | None = None


def cache_path(source: str, key: str) -> Path:
    """The path CachedSession would have written for this key.

    Duplicated arithmetic rather than an import, on purpose: if the fetcher's
    sharding changes, this must fail to find anything rather than silently
    follow it, because a fidelity audit that cannot find the raw source has to
    say so instead of reporting zero defects.
    """
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)[:120]
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return CACHE_ROOT / source / digest[:2] / f"{safe}.{digest[:8]}.gz"


def _read_cache(source: str, key: str) -> bytes | None:
    path = cache_path(source, key)
    if not path.exists():
        return None
    try:
        return gzip.decompress(path.read_bytes())
    except (OSError, gzip.BadGzipFile, MemoryError, EOFError):
        return None


_PMCID_RE = re.compile(r"(PMC\d+)")
_SETID_RE = re.compile(r"setid=([0-9a-fA-F-]{36})")
_NCT_RE = re.compile(r"(NCT\d{8})")
_REVID_RE = re.compile(r"revision id:\s*(\d+)", re.IGNORECASE)


def source_of(doc: CleanedDocument) -> str:
    url = doc.source_url.lower()
    if "europepmc.org" in url or "/pmc/" in url:
        return "europepmc"
    if "dailymed" in url:
        return "dailymed"
    if "medlineplus" in url:
        return "medlineplus"
    if "clinicaltrials.gov" in url:
        return "clinicaltrials"
    if "cancer.gov" in url:
        return "pdq"
    if "wikipedia.org" in url:
        return "wikipedia"
    return "unknown"


@lru_cache(maxsize=1)
def _medlineplus_index() -> dict[str, bytes]:
    """{topic url: that topic's <document> element}.

    MedlinePlus returns the whole topic inside the search response, so the raw
    for one document is an element of a shared file rather than a file.
    """
    index: dict[str, bytes] = {}
    for path in sorted((CACHE_ROOT / "medlineplus").rglob("search__*.gz")):
        try:
            root = ET.fromstring(gzip.decompress(path.read_bytes()))
        except (OSError, gzip.BadGzipFile, ET.ParseError, MemoryError, EOFError):
            continue
        for element in root.iter("document"):
            url = (element.get("url") or "").strip()
            if url and url not in index:
                index[url] = ET.tostring(element, encoding="utf-8")
    return index


@lru_cache(maxsize=1)
def _trials_index() -> dict[str, bytes]:
    """{NCT id: that study's JSON object}. The registry is paged, so one cache
    file holds hundreds of studies."""
    index: dict[str, bytes] = {}
    for path in sorted((CACHE_ROOT / "clinicaltrials").rglob("*.gz")):
        try:
            payload = json.loads(gzip.decompress(path.read_bytes()))
        except (OSError, gzip.BadGzipFile, json.JSONDecodeError, MemoryError, EOFError):
            continue
        for study in payload.get("studies") or []:
            nct = (
                ((study.get("protocolSection") or {}).get("identificationModule") or {})
                .get("nctId") or ""
            ).strip()
            if nct and nct not in index:
                index[nct] = json.dumps(study).encode("utf-8")
    return index


def resolve_raw(doc: CleanedDocument) -> RawDocument | None:
    source = source_of(doc)

    if source == "europepmc":
        match = _PMCID_RE.search(doc.source_url)
        if not match:
            return None
        key = f"ft__{match.group(1)}"
        payload = _read_cache("europepmc", key)
        return RawDocument(source, key, payload, cache_path(source, key)) if payload else None

    if source == "dailymed":
        match = _SETID_RE.search(doc.source_url)
        if not match:
            return None
        key = f"spl__{match.group(1)}"
        payload = _read_cache("dailymed", key)
        return RawDocument(source, key, payload, cache_path(source, key)) if payload else None

    if source == "pdq":
        path_part = re.sub(r"^https?://[^/]+", "", doc.source_url)
        key = "summary__" + re.sub(r"[^a-z0-9]+", "_", path_part.strip("/").lower())
        payload = _read_cache("pdq_catalog", key)
        return RawDocument(source, key, payload) if payload else None

    if source == "medlineplus":
        payload = _medlineplus_index().get(doc.source_url)
        return RawDocument(source, doc.source_url, payload) if payload else None

    if source == "clinicaltrials":
        match = _NCT_RE.search(doc.source_url)
        if not match:
            return None
        payload = _trials_index().get(match.group(1))
        return RawDocument(source, match.group(1), payload) if payload else None

    if source == "wikipedia":
        revid = ""
        for entry in doc.provenance:
            match = _REVID_RE.search(entry)
            if match:
                revid = match.group(1)
                break
        if not revid:
            return None
        key = f"revision__{revid}"
        payload = _read_cache("wikipedia", key)
        return RawDocument(source, key, payload) if payload else None

    return None


# --------------------------------------------------------------------------
# A categorised view of the raw source
# --------------------------------------------------------------------------
# Every word of the raw lands in exactly one bucket. `kept` is the prose the
# cleaner claims to carry through, held as paragraphs so the comparison can be
# aligned; the rest is loss the cleaner documents. The bucket names are what
# make the report actionable instead of a single percentage.
CATEGORIES = (
    "dropped_section",  # a whole section removed by title (Methods, Funding...)
    "references",       # citation markers and reference lists
    "figures_tables",   # figures, captions, labels, table grids
    "metadata",         # authors, affiliations, history, permissions
    "formulas",         # math, which the cleaners remove
    "links",            # link text - CONTENT, so a defect when lost
    "navigation",       # site chrome
    "markup",           # everything else structural
)

# A word missing from the cleaned document is EXPLAINED if it came from one of
# these buckets - a reference list, a figure caption, a table cell, an author
# list, a formula, site chrome, or a section the cleaner drops by title.
#
# `links` is deliberately NOT here. A JATS <ext-link> or a wikitext [[...|...]]
# renders as visible prose, so its text is content: "we analyzed the
# <ext-link>GSE113512</ext-link> dataset" means something the cleaned "we
# analyzed the dataset" does not. Excusing that loss is how the first version
# of this audit reported zero defects on the document that motivated it.
EXPLAINING_BUCKETS: tuple[str, ...] = (
    "dropped_section", "references", "figures_tables", "metadata",
    "formulas", "navigation", "markup",
)


@dataclass
class RawView:
    source: str
    kept_paragraphs: list[str] = field(default_factory=list)
    buckets: dict[str, str] = field(default_factory=dict)

    @property
    def kept(self) -> str:
        return "\n\n".join(self.kept_paragraphs)

    attributes: str = ""

    @property
    def all_text(self) -> str:
        """Everything the source says, for the insertion check only.

        Attribute values are included because some sources put words there: an
        SPL names its sections in `displayName`, so "Absorption" and
        "Hepatobiliary" are the label's own vocabulary even though they appear
        in no text node.
        """
        return (self.kept + "\n" + "\n".join(self.buckets.values())
                + "\n" + self.attributes)


def _tag(element: ET.Element) -> str:
    tag = element.tag
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


_JATS_CATEGORY: dict[str, str] = {
    "xref": "references", "ref-list": "references", "ref": "references",
    "fig": "figures_tables", "fig-group": "figures_tables",
    "table-wrap": "figures_tables", "table-wrap-group": "figures_tables",
    "table": "figures_tables", "graphic": "figures_tables",
    "inline-graphic": "figures_tables", "media": "figures_tables",
    "label": "figures_tables", "caption": "figures_tables",
    "disp-formula": "formulas", "inline-formula": "formulas",
    "tex-math": "formulas", "math": "formulas",
    "ack": "metadata", "fn": "metadata", "fn-group": "metadata",
    "author-notes": "metadata", "contrib-group": "metadata", "aff": "metadata",
    "permissions": "metadata", "history": "metadata", "object-id": "metadata",
    "supplementary-material": "metadata", "app-group": "metadata",
    "app": "metadata", "glossary": "metadata", "notes": "metadata",
    "funding-source": "metadata", "award-group": "metadata",
}

_JATS_PARAGRAPH_TAGS = frozenset({"p", "title", "list-item", "def", "term", "statement"})

# Rendered inline: the text stays in the sentence and only the target is
# bucketed. `ext-link` holds dataset accessions, gene database identifiers and
# trial registrations - "we analyzed the <ext-link>GSE113512</ext-link>
# dataset" - so treating it as markup deletes a content word and leaves a
# grammatical sentence behind, which is the worst possible failure shape.
_JATS_INLINE_LINK_TAGS = frozenset({"ext-link", "uri"})

# Link text that is itself an address, rather than words.
_URL_LIKE_RE = re.compile(
    r"^(?:(?:https?|ftp)://|www\.|doi:|10\.\d{4,}/)|^[\w.-]+\.[a-z]{2,6}(?:/|$)",
    re.IGNORECASE,
)


def _jats_section_title(sec: ET.Element) -> str:
    for child in sec:
        if _tag(child) == "title":
            return "".join(child.itertext()).strip()
    return ""


def jats_view(payload: bytes) -> RawView:
    """Categorise a JATS article.

    The section-drop decision is imported from the cleaner rather than
    re-stated, so the two cannot disagree about what Methods means.
    """
    from .pmc_cleaner import _DROP_SECTION_PREFIXES

    view = RawView("europepmc")
    buckets: dict[str, list[str]] = {name: [] for name in CATEGORIES}
    paragraphs: list[str] = []

    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        view.buckets = {name: "" for name in CATEGORIES}
        return view

    def walk(element: ET.Element, bucket: str | None, sink: list[str]) -> None:
        """Collect text. `bucket` None means 'kept prose'; `sink` accumulates
        the current paragraph."""
        name = _tag(element)
        if name in _JATS_INLINE_LINK_TAGS:
            shown = " ".join(element.itertext()).strip()
            buckets["links"].append(element.get(
                "{http://www.w3.org/1999/xlink}href", "") or "")
            if _URL_LIKE_RE.match(shown):
                # A bare link printed as its own address. Dropping it loses no
                # prose; keeping it reports "http", "ssbio", "cau", "kr" as
                # lost content words on every paper that cites a web tool.
                buckets["markup"].append(shown)
            else:
                if element.text:
                    sink.append(element.text)
                for child in element:
                    walk(child, None, sink)
            if element.tail:
                sink.append(element.tail)
            return
        category = _JATS_CATEGORY.get(name)
        if category is not None:
            buckets[category].append(" ".join(element.itertext()))
            if element.tail:
                sink.append(element.tail)
            return
        if bucket is not None:
            buckets[bucket].append(" ".join(element.itertext()))
            if element.tail:
                sink.append(element.tail)
            return

        starts_paragraph = name in _JATS_PARAGRAPH_TAGS
        local: list[str] = [] if starts_paragraph else sink
        if element.text:
            local.append(element.text)
        for child in element:
            walk(child, None, local)
        if starts_paragraph:
            text = re.sub(r"\s+", " ", "".join(local)).strip()
            if text:
                paragraphs.append(text)
        # A tail belongs to the PARENT's paragraph: the text after </xref> is
        # prose, which is why dropping an xref subtree does not lose the
        # sentence around it.
        if element.tail:
            sink.append(element.tail)

    for node in root.iter():
        if _tag(node) in ("abstract", "title-group"):
            walk(node, None, [])

    body = root.find(".//{*}body") or root.find(".//body")
    if body is not None:
        for child in body:
            if _tag(child) == "sec":
                title = _jats_section_title(child).lower().lstrip("0123456789. ")
                if title.startswith(_DROP_SECTION_PREFIXES):
                    buckets["dropped_section"].append(" ".join(child.itertext()))
                    continue
            walk(child, None, [])

    back = root.find(".//{*}back") or root.find(".//back")
    if back is not None:
        buckets["references"].append(" ".join(back.itertext()))

    view.kept_paragraphs = paragraphs
    view.buckets = {name: " ".join(value) for name, value in buckets.items()}
    return view


class _HtmlBuckets(HTMLParser):
    """Categorise an HTML or SPL page by the element its text sits in."""

    _DROP = {"script", "style", "noscript"}
    _NAV = {"nav", "header", "footer", "button", "aside", "select", "option"}
    _FIG = {"figure", "figcaption", "table", "thead", "tbody", "tr", "td", "th",
            "caption", "col", "colgroup"}
    _BLOCK = {"p", "li", "paragraph", "item", "h1", "h2", "h3", "h4", "h5", "h6",
              "title", "dd", "dt", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.buckets: dict[str, list[str]] = {name: [] for name in CATEGORIES}
        self.paragraphs: list[str] = []
        self._stack: list[str] = []
        self._current: list[str] = []

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._current)).strip()
        if text:
            self.paragraphs.append(text)
        self._current = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in ("br", "hr"):
            # A line break renders as whitespace. Without this, an SPL's
            # "<content>Absorption<br/></content>The median ..." tokenised as
            # the single word "absorptionthe", and the audit then reported
            # "Absorption" as a word the cleaner had invented.
            self._current.append(" ")
            return
        if tag in ("img", "meta", "link", "input"):
            return
        if tag in self._BLOCK:
            self._flush()
        self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self._BLOCK:
            self._flush()
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def _bucket(self) -> str | None:
        for tag in reversed(self._stack):
            if tag in self._DROP:
                return "markup"
            if tag in self._NAV:
                return "navigation"
            if tag in self._FIG:
                return "figures_tables"
        return None

    def handle_data(self, data: str) -> None:
        if not data.strip():
            return
        bucket = self._bucket()
        if bucket is None:
            self._current.append(data)
        else:
            self.buckets[bucket].append(data)

    def close(self) -> None:  # type: ignore[override]
        super().close()
        self._flush()


_ATTRIBUTE_VALUE_RE = re.compile(
    r'(?:displayName|title|alt|label|name|content)\s*=\s*"([^"]{2,200})"',
    re.IGNORECASE,
)


def html_view(payload: bytes, source: str) -> RawView:
    decoded = payload.decode("utf-8", "replace")
    parser = _HtmlBuckets()
    try:
        parser.feed(decoded)
        parser.close()
    except Exception:  # noqa: BLE001 - a malformed page must not abort an audit
        pass
    view = RawView(source)
    view.kept_paragraphs = parser.paragraphs
    view.buckets = {name: " ".join(value) for name, value in parser.buckets.items()}
    view.attributes = " ".join(_ATTRIBUTE_VALUE_RE.findall(decoded))
    return view


def medlineplus_view(payload: bytes) -> RawView:
    """A MedlinePlus <document> element: the summary is escaped HTML inside it."""
    view = RawView("medlineplus")
    buckets: dict[str, list[str]] = {name: [] for name in CATEGORIES}
    paragraphs: list[str] = []
    try:
        element = ET.fromstring(payload)
    except ET.ParseError:
        view.buckets = {name: "" for name in CATEGORIES}
        return view

    for content in element.iter("content"):
        name = (content.get("name") or "").strip().lower()
        text = unescape("".join(content.itertext()) or "")
        inner = html_view(text.encode("utf-8"), "medlineplus")
        if name in ("fullsummary", "title"):
            paragraphs.extend(inner.kept_paragraphs)
            for key, value in inner.buckets.items():
                if value:
                    buckets[key].append(value)
        else:
            buckets["metadata"].append(" ".join(inner.kept_paragraphs))
    for key in ("mesh-heading", "also-called", "group", "related-topic",
                "see-reference", "descriptor", "qualifier"):
        for node in element.iter(key):
            buckets["metadata"].append(" ".join(node.itertext()))

    view.kept_paragraphs = paragraphs
    view.buckets = {name: " ".join(value) for name, value in buckets.items()}
    return view


# Registry fields whose strings the trials cleaner writes out as prose. Keys
# outside this set are identifiers, dates, enums and sponsor metadata, which
# the cleaner renders as its own labelled lines rather than quoting.
_TRIALS_PROSE_KEYS = frozenset({
    "briefSummary", "detailedDescription", "eligibilityCriteria", "briefTitle",
    "officialTitle", "description", "measure", "timeFrame", "conditions",
    "keywords", "name", "otherNames", "armGroupLabels", "label",
    "interventionNames", "title",
})


def json_view(payload: bytes, source: str) -> RawView:
    """Every string in a JSON record, bucketed by whether the cleaner uses it
    as prose. Each prose string is its own paragraph."""
    view = RawView(source)
    buckets: dict[str, list[str]] = {name: [] for name in CATEGORIES}
    paragraphs: list[str] = []
    try:
        record = json.loads(payload)
    except json.JSONDecodeError:
        view.buckets = {name: "" for name in CATEGORIES}
        return view

    def walk(node: Any, inside_prose: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, inside_prose or key in _TRIALS_PROSE_KEYS)
        elif isinstance(node, list):
            for value in node:
                walk(value, inside_prose)
        elif node is not None:
            text = str(node).strip()
            if not text:
                return
            if inside_prose:
                # Eligibility criteria arrive as one string with newlines; each
                # line is a criterion and so a paragraph of its own.
                for line in re.split(r"\n+", text):
                    line = line.strip()
                    if line:
                        paragraphs.append(line)
            else:
                buckets["metadata"].append(text)

    walk(record, False)
    view.kept_paragraphs = paragraphs
    view.buckets = {name: " ".join(value) for name, value in buckets.items()}
    return view


# Wikitext constructs, each removed by the cleaner and each going to its own
# bucket so a loss can be attributed.
_WIKI_REF_RE = re.compile(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", re.DOTALL | re.IGNORECASE)
_WIKI_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_WIKI_FILE_RE = re.compile(r"\[\[(?:File|Image|Media):[^\]]*\]\]", re.IGNORECASE)
_WIKI_TABLE_RE = re.compile(r"\{\|.*?\|\}", re.DOTALL)
_WIKI_HEADING_RE = re.compile(r"^\s*(={2,6})\s*(.+?)\s*\1\s*$", re.MULTILINE)
_WIKI_TAIL_SECTIONS = (
    "references", "external links", "see also", "further reading",
    "bibliography", "notes", "sources", "citations",
)


def _strip_wiki_templates(text: str, sink: list[str]) -> str:
    """Remove `{{...}}` with nesting, collecting what was removed."""
    out: list[str] = []
    depth = 0
    index = 0
    start = 0
    while index < len(text):
        if text.startswith("{{", index):
            if depth == 0:
                start = index
            depth += 1
            index += 2
        elif text.startswith("}}", index) and depth:
            depth -= 1
            index += 2
            if depth == 0:
                sink.append(text[start:index])
        else:
            if depth == 0:
                out.append(text[index])
            index += 1
    return "".join(out)


def wikitext_view(payload: bytes) -> RawView:
    """Categorise a wikitext revision.

    Link TEXT is kept prose, not markup: `[[Hodgkin lymphoma|the lymphoma]]`
    renders as "the lymphoma", and losing it would lose a content word.
    """
    view = RawView("wikipedia")
    buckets: dict[str, list[str]] = {name: [] for name in CATEGORIES}
    try:
        record = json.loads(payload)
        text = record.get("wikitext") or ""
    except json.JSONDecodeError:
        view.buckets = {name: "" for name in CATEGORIES}
        return view

    for pattern, bucket in (
        (_WIKI_COMMENT_RE, "markup"),
        (_WIKI_REF_RE, "references"),
        (_WIKI_FILE_RE, "figures_tables"),
        (_WIKI_TABLE_RE, "figures_tables"),
    ):
        buckets[bucket].extend(pattern.findall(text))
        text = pattern.sub(" ", text)

    removed_templates: list[str] = []
    text = _strip_wiki_templates(text, removed_templates)
    buckets["markup"].extend(removed_templates)

    # Everything from the first tail section onwards is dropped by the cleaner.
    cut = len(text)
    for match in _WIKI_HEADING_RE.finditer(text):
        if match.group(2).strip().lower() in _WIKI_TAIL_SECTIONS:
            cut = min(cut, match.start())
    buckets["dropped_section"].append(text[cut:])
    text = text[:cut]

    # Link syntax: keep the displayed text, bucket the target.
    def piped_link(match: re.Match[str]) -> str:
        target, _, shown = match.group(1).partition("|")
        buckets["links"].append(target)
        return shown or target

    text = re.sub(r"\[\[([^\]]+)\]\]", piped_link, text)
    text = re.sub(r"\[(?:https?|ftp)://\S+?(?:\s+([^\]]*))?\]",
                  lambda m: m.group(1) or " ", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    # A renderer resolves these; leaving them makes "4000&nbsp;g" tokenise as
    # the word "nbsp" and the quantity "4000 g" look lost.
    text = unescape(text)

    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        block = _WIKI_HEADING_RE.sub(lambda m: m.group(2), block)
        for line in block.splitlines():
            line = re.sub(r"^\s*[*#:;]+\s*", "", line)
            line = re.sub(r"\s+", " ", line).strip()
            if len(line) > 1:
                paragraphs.append(line)

    view.kept_paragraphs = paragraphs
    view.buckets = {name: " ".join(value) for name, value in buckets.items()}
    return view


# --------------------------------------------------------------------------
# What each cleaner documents itself as removing INLINE, and what it adds
# --------------------------------------------------------------------------
def _dropped_paragraph_patterns(source: str) -> tuple[Any, ...]:
    """Regexes for whole raw paragraphs a cleaner discards.

    These are out of scope rather than lost: a PDQ summary's "contact NCI's
    Cancer Information Service" paragraph is navigation with a phone number in
    it, and the "Physician Data Query (PDQ) is the National Cancer Institute's
    ..." block is the boilerplate that appears in all 330 summaries.
    """
    if source == "pdq":
        from .pdq_cleaner import _BOILERPLATE_PARAGRAPH_RE
        return (_BOILERPLATE_PARAGRAPH_RE,)
    if source == "medlineplus":
        from .medlineplus_cleaner import _DROP_HEADING_RE
        return (_DROP_HEADING_RE,)
    return ()


def _inline_removal_patterns(source: str) -> tuple[Any, ...]:
    """Regexes, imported from the cleaner, for spans it deletes inside prose.

    Imported rather than restated so the audit cannot drift from the code it is
    auditing: if a cleaner stops removing cross-references, this stops excusing
    their disappearance in the same commit.
    """
    if source == "dailymed":
        from .dailymed_cleaner import _SECTION_REF_RE, _XREF_RE
        # The cleaner's own `_SECTION_REF_RE` matches "(2.2)" but not
        # "(1.2, 2.1)", which an SPL Highlights block writes constantly. The
        # comma-tolerant form is added here so Part 1's numbers are not
        # dominated by section pointers; whether cleaned documents retain the
        # comma form as leftover markup is a separate question, and Part 2's
        # artifact scan answers it.
        comma_refs = re.compile(r"\(\s*\d+(?:\.\d+)*(?:\s*,\s*\d+(?:\.\d+)*)+\s*\)")
        tables = re.compile(r"\b(?:Table|Figure)s?\s+\d+(?:\s*[-\u2013\u2014]\s*\d+)?", re.IGNORECASE)
        return (_XREF_RE, _SECTION_REF_RE, comma_refs, tables)
    if source == "pdq":
        # PDQ citation groups are matched after the parser has replaced each
        # marker with a sentinel, so the shipped pattern cannot be applied to
        # raw text. This is the same shape against the raw: a bracketed run of
        # numbers and separators.
        return (re.compile(r"\[\s*\d+(?:[\s,;\u2013\u2014-]+\d+)*\s*\]"),)
    return ()


# Words the cleaners write themselves. These are the only strings allowed to
# appear in a cleaned document without appearing in its raw source, and the
# list is printed in the fidelity report so that it is auditable rather than a
# quiet escape hatch. Each entry is a label the cleaner composes around a
# source value - "Overall status: Terminated" - not prose about the content.
GENERATED_VOCABULARY: dict[str, frozenset[str]] = {
    "clinicaltrials": frozenset(
        "overall status study type phase primary purpose allocation masking "
        "enrollment start completion date actual estimated record identifier "
        "lead sponsor interventional observational not stated non randomized "
        "none single double triple quadruple blind participant investigator "
        "outcomes assessor care provider treatment prevention diagnostic "
        "supportive screening health services research basic science "
        "eligibility criteria conditions studied interventions study arms "
        "primary outcome measures secondary outcome measures design "
        "the record lists registry keywords arms and interventions "
        "eligible sex maximum minimum age years months weeks healthy "
        "volunteers accepted inclusion exclusion criteria these this "
        "time frame measure outcome following".split()
    ),
    "dailymed": frozenset("active moiety labeler label effective version".split()),
    "europepmc": frozenset("abstract introduction results discussion "
                           "conclusions keywords journal published doi".split()),
    "medlineplus": frozenset("also listed as mesh terms".split()),
    # "Table notes:" labels the footnote block the source attaches to a table,
    # and "(table truncated)" is the cleaner telling the reader that rows were
    # cut by the word budget - an inserted string, declared rather than quietly
    # excused, because a reader seeing a short table deserves to know.
    "pdq": frozenset("go to patient version health professional "
                     "table notes truncated".split()),
    "wikipedia": frozenset(),
}


def raw_view(raw: RawDocument) -> RawView:
    if raw.source == "europepmc":
        return jats_view(raw.payload)
    if raw.source == "medlineplus":
        return medlineplus_view(raw.payload)
    if raw.source == "clinicaltrials":
        return json_view(raw.payload, raw.source)
    if raw.source == "wikipedia":
        return wikitext_view(raw.payload)
    return html_view(raw.payload, raw.source)


# --------------------------------------------------------------------------
# Paragraph alignment
# --------------------------------------------------------------------------
def _signature(text: str) -> Counter[str]:
    return Counter(words(text))


def shingles(tokens: list[str], width: int) -> set[tuple[str, ...]]:
    if width <= 0 or len(tokens) < width:
        return set()
    return {tuple(tokens[i:i + width]) for i in range(len(tokens) - width + 1)}


SHINGLE_WIDTH = 8


COVERAGE_FLOOR = 0.5

# Drift runs the same test the other way round and takes any single matching
# run as proof the text came from the source. Eight words in a row do not
# coincide, and the majority rule rejects legitimately merged paragraphs.
ANY_RUN = 1e-9

# Attributing a missing word to the cleaner requires the paragraph to be
# essentially wholly present. At the 0.5 coverage floor a half-trimmed
# paragraph still counts as carried through, and its trimmed tail then reads
# as loss - which is how "400 mg/m2" and "P = .003" were reported missing from
# 697 of 916 documents whose cleaner had simply filled its word budget.
LOSS_COVERAGE_FLOOR = 0.9

# A paragraph drifts only if it ALSO contains this many distinct words the
# source does not have. Without it, every sentence a cleaner composes from
# source values - "Overall status: Terminated." - counts as drift, which put
# all 1,400 trial records at 17.6%.
DRIFT_MIN_NOVEL_WORDS = 3


def covered_paragraphs(
    cleaned_prose: str,
    raw_paragraphs: list[str],
    width: int = SHINGLE_WIDTH,
    floor: float = COVERAGE_FLOOR,
) -> list[int]:
    """Indices of the raw paragraphs this document actually carried through.

    A paragraph counts as carried through when at least half its 8-word
    verbatim runs appear in the cleaned prose. Short paragraphs are tested at
    their own length, down to three words; anything shorter is not distinctive
    enough to decide either way and is left out of scope.

    WHY VERBATIM. An earlier version scored bag-of-word overlap, and clinical
    prose shares too much vocabulary with itself: a cleaned paragraph would
    "match" a raw paragraph it was not derived from, and every word of that raw
    paragraph then looked lost.

    WHY A MAJORITY. Requiring one matching run was not enough either. A
    research abstract restates sentences from its own introduction, so one
    shared run marked the entire abstract carried through, and every word
    unique to the abstract was then reported missing from a document that never
    claimed to contain it.

    Both choices cost sensitivity: a paragraph the cleaner reworded is judged
    not carried through, so its real losses go unexamined. That is the right
    direction to be wrong in, because the alternative manufactures defects, and
    a fidelity audit nobody believes is worth nothing.
    """
    cleaned_tokens = words(cleaned_prose)
    index: dict[int, set[tuple[str, ...]]] = {}
    covered: list[int] = []
    for position, paragraph in enumerate(raw_paragraphs):
        tokens = words(paragraph)
        size = min(width, len(tokens))
        if size < 3:
            continue
        if size not in index:
            index[size] = shingles(cleaned_tokens, size)
        runs = shingles(tokens, size)
        if not runs:
            continue
        matched = len(runs & index[size])
        if matched and matched / len(runs) >= floor:
            covered.append(position)
    return covered


# --------------------------------------------------------------------------
# The comparison
# --------------------------------------------------------------------------
@dataclass
class Finding:
    kind: str
    document: str
    token: str
    context: str = ""


@dataclass
class DocumentFidelity:
    document: str
    tier: str
    source: str
    resolved: bool
    raw_paragraphs: int = 0
    cleaned_paragraphs: int = 0
    aligned_paragraphs: int = 0
    wholly_covered_paragraphs: int = 0
    aligned_raw_words: int = 0
    covered_vocabulary: int = 0
    unmatched_cleaned_paragraphs: int = 0
    judgeable_paragraphs: int = 0
    aligned_cleaned_words: int = 0
    unexplained_losses: int = 0
    lost_quantity_count: int = 0
    lost_code_count: int = 0
    loss_by_bucket: dict[str, int] = field(default_factory=dict)
    inserted: list[Finding] = field(default_factory=list)
    lost_quantities: list[Finding] = field(default_factory=list)
    lost_codes: list[Finding] = field(default_factory=list)
    other_loss: list[Finding] = field(default_factory=list)

    @property
    def drift_rate(self) -> float:
        """Share of the document's JUDGEABLE paragraphs - three words or more -
        that the raw source does not contain anywhere.

        Above a few percent means the document and the cached source are not
        the same version of the page. Paragraphs shorter than three words are
        excluded from both sides: "- Anemia" cannot be attributed to a source
        or denied to it, and counting such bullets as drift put a Wikipedia
        article cleaned from the exact cached revision at 14.7%."""
        if not self.judgeable_paragraphs:
            return 0.0
        return self.unmatched_cleaned_paragraphs / self.judgeable_paragraphs

    @property
    def alignment_rate(self) -> float:
        if not self.cleaned_paragraphs:
            return 0.0
        return self.aligned_paragraphs / self.cleaned_paragraphs

    @property
    def unexplained_share(self) -> float:
        """Distinct source words absent from the document, over distinct source
        words. Both sides are distinct words because the checks are
        presence-based; mixing a distinct numerator with a total-token
        denominator would understate it by the corpus's type-token ratio."""
        if not self.covered_vocabulary:
            return 0.0
        return self.unexplained_losses / self.covered_vocabulary


def _context(text: str, token: str, width: int = 110) -> str:
    at = text.lower().find(token.lower())
    if at == -1:
        return re.sub(r"\s+", " ", text[:width]).strip()
    start = max(0, at - width // 3)
    return re.sub(r"\s+", " ", text[start:start + width]).strip()


def audit_document(path: Path, max_examples: int = 6) -> DocumentFidelity:
    """Compare one cleaned document with the raw bytes it came from.

    Two stages, deliberately separate. Alignment answers "which raw paragraphs
    did this document carry through at all", which is what keeps the cleaners'
    documented word-budget trimming out of the loss figure. The content checks
    then run those paragraphs against the WHOLE cleaned prose, because a
    cleaner is free to merge, split and reorder paragraphs and only the
    document as a whole has to be faithful.
    """
    doc = load_cleaned(path)
    source = source_of(doc)
    raw = resolve_raw(doc)
    if raw is None:
        return DocumentFidelity(doc.name, doc.tier, source, resolved=False)

    view = raw_view(raw)
    result = DocumentFidelity(
        document=doc.name, tier=doc.tier, source=source, resolved=True,
        raw_paragraphs=len(view.kept_paragraphs),
        cleaned_paragraphs=len(doc.paragraphs),
    )

    cleaned_prose = doc.prose
    cleaned_words = Counter(words(cleaned_prose))
    cleaned_codes = Counter(codes(cleaned_prose))
    cleaned_quantities = Counter(quantities(cleaned_prose))

    all_raw_words = Counter(words(view.all_text))
    bucket_words = {name: Counter(words(text)) for name, text in view.buckets.items()}
    result.loss_by_bucket = {name: sum(counter.values())
                             for name, counter in bucket_words.items()}
    explaining = Counter()
    for name in EXPLAINING_BUCKETS:
        explaining.update(bucket_words.get(name, Counter()))

    generated = GENERATED_VOCABULARY.get(source, frozenset())

    # 1. Inserted or altered words: in the cleaned prose, nowhere in the raw
    # source at all. Checked against the whole raw, buckets included, so a word
    # the cleaner lifted out of a table is not called an invention; and against
    # the cleaner's own declared vocabulary, so its labels are not either.
    for token in cleaned_words:
        if all_raw_words.get(token, 0) or token in generated:
            continue
        if len(result.inserted) < max_examples * 5:
            result.inserted.append(
                Finding("inserted_word", doc.name, token, _context(cleaned_prose, token))
            )

    # 2 and 3. Loss, over the raw paragraphs this document covers.
    removals = _inline_removal_patterns(source)
    dropped = _dropped_paragraph_patterns(source)
    result.aligned_paragraphs = len(
        covered_paragraphs(cleaned_prose, view.kept_paragraphs)
    )
    covered = covered_paragraphs(
        cleaned_prose, view.kept_paragraphs, floor=LOSS_COVERAGE_FLOOR
    )
    result.wholly_covered_paragraphs = len(covered)

    # THE REVERSE DIRECTION. Coverage asks how much of the source reached the
    # document. This asks how much of the document is NOT in the source - a
    # paragraph the cleaner could not have produced from these bytes.
    #
    # It is how source drift shows up. `non_small_cell_lung_cancer.md` states
    # AJCC T1 as "without bronchoscopic evidence of invasion more proximal
    # than the lobar bronchus"; the cached page says "or in a lobar or more
    # peripheral bronchus", and neither string appears in the other document.
    # Nothing is corrupted - the summary was re-issued after the corpus was
    # built - but a reader is being shown superseded staging, which is worth
    # a number rather than a shrug.
    # Compared against ALL the raw text, buckets included. A markdown
    # table row IS in the source - as table cells, which the bucketing
    # puts outside kept prose - so comparing against kept prose alone
    # scored every table row as drift and put breast_cancer.md at 31%
    # on a document whose tables had just been verified cell by cell.
    raw_prose = view.all_text
    judgeable = [index for index, paragraph in enumerate(doc.paragraphs)
                 if len(words(paragraph)) >= 3]
    matched = set(covered_paragraphs(raw_prose, doc.paragraphs, floor=ANY_RUN))
    raw_vocabulary = set(words(raw_prose))
    generated = GENERATED_VOCABULARY.get(source, frozenset())
    result.judgeable_paragraphs = len(judgeable)
    drifted = 0
    for index in judgeable:
        if index in matched:
            continue
        novel = {token for token in set(words(doc.paragraphs[index]))
                 if token not in raw_vocabulary and token not in generated}
        if len(novel) >= DRIFT_MIN_NOVEL_WORDS:
            drifted += 1
    result.unmatched_cleaned_paragraphs = drifted
    result.aligned_cleaned_words = len(cleaned_words.values()) and sum(cleaned_words.values())

    # The covered raw paragraphs are pooled and compared with the cleaned
    # document ONCE. Comparing paragraph by paragraph double-counts any word
    # that appears in two of them, since the cleaned document holds one copy.
    pooled: list[str] = []
    for raw_index in covered:
        raw_text = view.kept_paragraphs[raw_index]
        if any(pattern.search(raw_text) for pattern in dropped):
            continue
        for pattern in removals:
            raw_text = pattern.sub(" ", raw_text)
        pooled.append(raw_text)
    covered_text = "\n\n".join(pooled)
    result.aligned_raw_words = len(words(covered_text))
    result.covered_vocabulary = len(set(words(covered_text)))

    # PRESENCE, not count. A word the source states twice and the document
    # states once is not a loss: an FDA label repeats its entire Indications
    # section in the Highlights block, and every cleaner de-duplicates. What
    # matters is whether the token reaches the document at all.
    for token in Counter(words(covered_text)):
        if cleaned_words.get(token, 0) or explaining.get(token, 0):
            continue
        result.unexplained_losses += 1
        if len(result.other_loss) < max_examples:
            result.other_loss.append(
                Finding("lost_word", doc.name, token, _context(covered_text, token))
            )

    for token in Counter(quantities(covered_text)):
        if cleaned_quantities.get(token, 0):
            continue
        result.lost_quantity_count += 1
        if len(result.lost_quantities) < max_examples:
            result.lost_quantities.append(
                Finding("lost_quantity", doc.name, token, _context(covered_text, token))
            )

    for token in Counter(codes(covered_text)):
        if cleaned_codes.get(token, 0):
            continue
        result.lost_code_count += 1
        if len(result.lost_codes) < max_examples:
            result.lost_codes.append(
                Finding("lost_code", doc.name, token, _context(covered_text, token))
            )

    return result
