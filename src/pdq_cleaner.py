"""
NCI PDQ (Physician Data Query) HTML -> structured markdown.

PDQ is a public-domain NIH database of cancer information summaries, published
in parallel PATIENT and HEALTH PROFESSIONAL versions. Those two versions map
onto this project's patient_facing and clinical_reference tiers. The content is
real and authoritative; the HTML it arrives in is not clean, and it cannot be
treated as markdown that merely needs its tags stripped.

WHAT HAD TO BE HANDLED, found by reading real pages rather than assumed
----------------------------------------------------------------------
Measured on the breast (health professional) and non-small cell lung (patient)
pages as fetched in September 2026:

  * INLINE CITATIONS - 551 of them on one page, as `[<a href="#cit/...">1</a>]`.
    This is the most dangerous item. This project cites sources as `[n]` and
    verifies every `[n]` in an answer against the context blocks. A PDQ
    reference number left in a chunk would be indistinguishable from a real
    citation, and the model is prone to copying it. Every citation group is
    removed, and a test asserts no bracketed number survives cleaning.
  * LEVEL-OF-EVIDENCE TAGS - 191 on one page, as `[<a href="javascript:
    popWindow(...)">Level of evidence B1</a>]`. These are clinically meaningful
    (how strong the trial evidence is), so they are KEPT, rewritten as
    "(Level of evidence B1)" so they no longer look like citations either.
  * REFERENCE LISTS - an `<h6>References</h6>` followed by an `<ol>` at the end
    of each section. Dropped: they are bibliography, not content.
  * TABLES with `rowspan` / `colspan` - staging definitions, histological
    subtypes. Flattened to pipe rows on a filled grid, so a cell spanning eleven
    rows is repeated on each row instead of leaving ten rows with a missing
    first column.
  * KEY POINTS boxes (patient version) - a bullet summary at the top of each
    section that restates the headings below it. Dropped: they would produce
    near-duplicate chunks that compete with the real content.
  * FIGURES - anatomy drawings with long alt text. Dropped.
  * "In This Section" navigation, "Current Clinical Trials" stubs, "About This
    PDQ Summary", "Latest Updates to This Summary" - dropped. Generic clinical
    trial and follow-up boilerplate, which is nearly identical in every patient
    summary, is dropped too, for the same near-duplicate reason.
  * The page's "Updated:" date is kept as provenance.

PARSING WITHOUT A NEW DEPENDENCY
--------------------------------
The project parses HTML with the standard library only (see
legal_reference_cleaner.py). This module keeps that: `html.parser` is a real
tokenizer, and a small tree builder on top of it handles PDQ's unclosed `<p>`,
`<li>` and `<td>` and its void elements.

THE BUDGET
----------
A health-professional summary runs to tens of thousands of words; indexed
whole, one of them would swamp the corpus. Each document is trimmed to a word
budget that is WATER-FILLED hierarchically - across top-level sections, then
across the subsections inside each - reusing the allocator from
legal_cleaner.py. Filling top to bottom would keep the incidence statistics and
lose every treatment-by-stage section; water-filling keeps some of everything.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser

from .legal_cleaner import _allocate
from .legal_reference_cleaner import _trim_paragraphs

# --------------------------------------------------------------------------
# A minimal DOM
# --------------------------------------------------------------------------
_VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "source", "track", "wbr",
})
# Elements whose start tag implicitly closes an open element of the same kind.
_SELF_CLOSING_SIBLINGS = frozenset({"p", "li", "td", "th", "tr", "option"})


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list = field(default_factory=list)   # Node | str

    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def iter(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.iter()

    def find_all(self, tag: str) -> list["Node"]:
        return [n for n in self.iter() if n.tag == tag]


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack: list[Node] = [self.root]

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _SELF_CLOSING_SIBLINGS and self.stack[-1].tag == tag:
            self.stack.pop()
        node = Node(tag, {k: (v or "") for k, v in attrs})
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag.lower(), {k: (v or "") for k, v in attrs}))

    def handle_endtag(self, tag):
        tag = tag.lower()
        # Pop to the matching open element. An end tag with no open match is
        # stray markup and is ignored rather than allowed to unwind the tree.
        for depth in range(len(self.stack) - 1, 0, -1):
            if self.stack[depth].tag == tag:
                del self.stack[depth:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_html(page: str) -> Node:
    builder = _TreeBuilder()
    builder.feed(page)
    builder.close()
    return builder.root


# --------------------------------------------------------------------------
# Inline text
# --------------------------------------------------------------------------
_CITE = "\x00CITE\x00"
_LOE_OPEN, _LOE_CLOSE = "\x00LOE:", "\x00"
_SKIP_INLINE = frozenset({"script", "style", "figure", "img", "noscript", "button"})

# A bracket group holding only citation sentinels, commas, dashes and spaces.
_CITATION_GROUP_RE = re.compile(r"\s*\[\s*(?:\x00CITE\x00[\s,;–—-]*)+\]")
_LOE_GROUP_RE = re.compile(r"\[\s*\x00LOE:(.*?)\x00\s*\]")
_WS_RE = re.compile(r"[ \t\r\f\v ]+")


def _inline_raw(node: Node) -> str:
    parts: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
            continue
        if child.tag in _SKIP_INLINE:
            continue
        if child.tag == "br":
            parts.append(" ")
            continue
        if child.tag == "sup" or "sup" in child.classes():
            text = clean_inline(_inline_raw(child))
            # Table footnote markers are dropped: rendered inline they fuse into
            # the word and produce "Pathologicala", "Tisb". PDQ marks them with
            # <span class="sup">, not a <sup> tag, so both forms are matched.
            # Numeric superscripts are exponents and are kept.
            if re.fullmatch(r"[a-z](?:,\s*[a-z])*", text):
                continue
            parts.append(f"^{text}" if text else "")
            continue
        if child.tag == "a":
            href = child.attrs.get("href", "")
            text = _inline_raw(child)
            if href.startswith("#cit/"):
                parts.append(_CITE)
                continue
            # Detected by TEXT: the popup call is in onclick, not href, and
            # keying on href silently left all 183 tags on the breast page as
            # bracketed "[Level of evidence B1]" - still citation-shaped.
            if text.strip().lower().startswith("level of evidence"):
                parts.append(f"{_LOE_OPEN}{text.strip()}{_LOE_CLOSE}")
                continue
            parts.append(text)
            continue
        parts.append(_inline_raw(child))
    return "".join(parts)


def clean_inline(raw: str) -> str:
    """Resolve citation / evidence sentinels and normalise whitespace."""
    text = _CITATION_GROUP_RE.sub("", raw)
    text = _LOE_GROUP_RE.sub(lambda m: f"({m.group(1).strip()})", text)
    # Any sentinel not inside a well-formed bracket group is still a citation.
    text = text.replace(_CITE, "")
    text = re.sub(r"\x00LOE:(.*?)\x00", r"(\1)", text)
    text = _WS_RE.sub(" ", text.replace("\n", " "))
    # A period is stray punctuation only when no digit follows it. Without
    # the lookahead this turns the statistic "P = .03" into "P =.03" - a
    # form no journal prints, and one token where there were two.
    text = re.sub(r"\s+([,;:)]|\.(?!\d))", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    return text.strip()


def inline_text(node: Node) -> str:
    return clean_inline(_inline_raw(node))


# --------------------------------------------------------------------------
# Blocks: paragraphs, lists, tables
# --------------------------------------------------------------------------
def _nested_lists(item: Node) -> list[Node]:
    """Sub-lists of a list item, including ones wrapped in a <div>.

    PDQ wraps nested lists in <div class="pdq-content-list">. Looking only for
    direct <ul>/<ol> children missed them, so every sub-item was folded into
    the parent item's text - "Chemotherapy. Docetaxel.Docetaxel plus
    ramucirumab.Datopotamab deruxtecan." - one fused line per item.
    """
    found: list[Node] = []
    for child in item.children:
        if not isinstance(child, Node) or child.tag == "li":
            continue
        if child.tag in ("ul", "ol"):
            found.append(child)
        elif child.tag == "div":
            found.extend(_nested_lists(child))
    return found


def _list_lines(node: Node, depth: int = 0) -> list[str]:
    lines: list[str] = []
    for item in node.children:
        if not isinstance(item, Node) or item.tag != "li":
            continue
        nested = _nested_lists(item)
        nested_ids = {id(n) for n in nested}

        def strip_nested(n: Node) -> Node:
            return Node(n.tag, n.attrs, [
                strip_nested(c) if isinstance(c, Node) else c
                for c in n.children
                if not (isinstance(c, Node) and id(c) in nested_ids)
            ])

        text = inline_text(strip_nested(item))
        if text:
            lines.append(f"{'  ' * depth}- {text}")
        for sub in nested:
            lines.extend(_list_lines(sub, depth + 1))
    return lines


def table_text(table: Node) -> str:
    """Flatten a table onto a filled grid, honouring rowspan and colspan."""
    caption = next((inline_text(c) for c in table.find_all("caption")), "")
    rows: list[list[str]] = []
    pending: dict[int, tuple[str, int]] = {}   # column -> (text, rows still to fill)
    footnotes: list[str] = []

    for section in (n for n in table.iter() if n.tag in ("thead", "tbody", "tfoot")):
        for tr in (c for c in section.children if isinstance(c, Node) and c.tag == "tr"):
            cells = [c for c in tr.children if isinstance(c, Node) and c.tag in ("td", "th")]
            if section.tag == "tfoot":
                footnotes.extend(t for t in (inline_text(c) for c in cells) if t)
                continue
            row: list[str] = []
            col = 0
            queue = list(cells)
            while queue or col in pending:
                if col in pending:
                    text, left = pending[col]
                    row.append(text)
                    if left > 1:
                        pending[col] = (text, left - 1)
                    else:
                        del pending[col]
                    col += 1
                    continue
                cell = queue.pop(0)
                text = inline_text(cell)
                span = int(cell.attrs.get("colspan") or 1)
                down = int(cell.attrs.get("rowspan") or 1)
                for offset in range(span):
                    row.append(text)
                    if down > 1:
                        pending[col + offset] = (text, down - 1)
                col += span
            if any(c for c in row):
                rows.append(row)

    lines = []
    if caption:
        lines.append(f"**{caption}**")
    for index, row in enumerate(rows):
        # Collapse a colspan repeated across the whole row into one cell.
        if len(set(row)) == 1 and len(row) > 1:
            row = [row[0]]
        lines.append("| " + " | ".join(c or " " for c in row) + " |")
        if index == 0 and len(rows) > 1:
            lines.append("|" + " --- |" * len(row))
    if footnotes:
        lines.append("Table notes: " + " ".join(footnotes))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------
# Whole sections dropped by heading. Matched case-insensitively as substrings.
DROP_HEADINGS = (
    "about this pdq summary",
    "latest updates to this summary",
    "changes to this summary",
    "current clinical trials",
    "to learn more about",
    "keeping up with",
    # Patient-version boilerplate, nearly identical in every summary.
    "clinical trial",
    "follow-up test",
    "follow-up care",
    "may cause side effects",
)


# Paragraph-level boilerplate. Patient summaries end most treatment sections
# with the same trial-search and cross-reference sentences; left in, they land
# in the chunk that answers a treatment question and read as content.
_BOILERPLATE_PARAGRAPH_RE = re.compile(
    r"^(?:Use our clinical trial search|Learn more about these treatments"
    r"|General information about clinical trials is also available"
    r"|Talk with your (?:doctor|health care team) about (?:taking part in )?clinical trials)",
    re.IGNORECASE,
)


@dataclass
class PDQSection:
    level: int                  # 2 for h2, 3 for h3 ...
    heading: str
    # Ordered content: str blocks and nested PDQSection, in page order.
    items: list = field(default_factory=list)

    def word_count(self) -> int:
        total = len(self.heading.split())
        for item in self.items:
            total += item.word_count() if isinstance(item, PDQSection) else len(item.split())
        return total


def _heading_of(section: Node) -> tuple[int, str] | None:
    for node in section.iter():
        if node is section:
            continue
        if node.tag == "section":
            return None
        if node.tag in ("h2", "h3", "h4", "h5"):
            return int(node.tag[1]), inline_text(node)
    return None


def _is_dropped(heading: str) -> bool:
    lowered = heading.lower()
    return any(marker in lowered for marker in DROP_HEADINGS)


def _collect(node: Node, own_heading: Node | None, out: list, state: dict) -> None:
    """Walk `node` in page order, appending text blocks and subsections to `out`."""
    for child in node.children:
        if isinstance(child, str):
            text = clean_inline(child)
            if text:
                out.append(text)
            continue
        tag = child.tag
        classes = child.classes()

        if child is own_heading:
            continue
        if tag == "section":
            sub = build_section(child)
            if sub is not None:
                out.append(sub)
            continue
        if tag in ("nav", "figure", "script", "style", "noscript", "form") or \
                classes & {"key-points", "in-this-section"}:
            continue
        if tag == "h6":
            # "References" introduces the bibliography <ol> that follows it.
            state["skip_next_list"] = "reference" in inline_text(child).lower()
            continue
        if tag in ("ul", "ol"):
            if state.pop("skip_next_list", False):
                continue
            lines = _list_lines(child)
            if lines:
                out.append("\n".join(lines))
            continue
        if tag == "table":
            text = table_text(child)
            if text:
                out.append(text)
            continue
        if tag == "p":
            text = inline_text(child)
            if text and not _BOILERPLATE_PARAGRAPH_RE.match(text):
                out.append(text)
            continue
        if tag in ("h2", "h3", "h4", "h5"):
            continue
        _collect(child, own_heading, out, state)


def build_section(node: Node) -> PDQSection | None:
    found = _heading_of(node)
    if found is None:
        return None
    level, heading = found
    if not heading or _is_dropped(heading):
        return None
    heading_node = next(
        (n for n in node.iter() if n is not node and n.tag == f"h{level}"), None
    )
    section = PDQSection(level=level, heading=heading)
    _collect(node, heading_node, section.items, {})
    # A section left with nothing but empty subsections carries no content.
    if not any(isinstance(i, str) for i in section.items) and not any(
        isinstance(i, PDQSection) and i.word_count() > len(i.heading.split())
        for i in section.items
    ):
        return None
    return section


@dataclass
class PDQDocument:
    title: str
    url: str
    version: str                # "patient" | "health professional"
    updated: str
    board: str
    sections: list[PDQSection]
    # "pdq" for a PDQ summary; "nci_page" for NCI's plain-language cancer.gov
    # pages, which are NOT PDQ and are labelled as such in the header.
    source_kind: str = "pdq"
    page_urls: list = field(default_factory=list)

    def word_count(self) -> int:
        return sum(s.word_count() for s in self.sections)


def _top_level_sections(root: Node) -> list[Node]:
    """Sections that are not nested inside another section."""
    found: list[Node] = []

    def walk(node: Node) -> None:
        for child in node.children:
            if not isinstance(child, Node):
                continue
            if child.tag == "section":
                found.append(child)
                continue
            walk(child)

    walk(root)
    return found


def parse_pdq_page(page: str, url: str) -> PDQDocument:
    root = parse_html(page)
    h1 = next((n for n in root.iter() if n.tag == "h1"), None)
    title = inline_text(h1) if h1 else "PDQ Summary"
    title = re.sub(r"\s+", " ", title).strip()  # as the page states it: dashes and case are not rewritten

    updated = ""
    match = re.search(r"Updated:</strong>\s*<time[^>]*>([^<]+)</time>", page)
    if match:
        updated = unescape(match.group(1)).strip()
    board = ""
    match = re.search(r"PDQ[^<]{0,40}?Editorial Board", unescape(re.sub(r"<[^>]+>", " ", page)))
    if match:
        board = re.sub(r"\s+", " ", match.group(0)).strip()

    # The URL carries `/patient/` for the cancer-type summaries but NOT for the
    # supportive-care and coping pages, whose own title says "- Patient Version".
    # Reading the URL alone labelled 22 patient pages "health professional".
    version = ("patient" if ("/patient/" in url or re.search(r"[–—-]\s*Patient Version\s*$", title))
               else "health professional")
    sections = [s for s in (build_section(n) for n in _top_level_sections(root)) if s]
    return PDQDocument(title=title, url=url, version=version, updated=updated,
                       board=board, sections=sections)


# --------------------------------------------------------------------------
# Budget and rendering
# --------------------------------------------------------------------------
# Below this, a subsection's share is too small to say anything; it is dropped
# whole rather than kept as a heading over one clipped sentence.
MIN_SUBSECTION_WORDS = 40


def _is_table(block: str) -> bool:
    return block.startswith("**Table") or block.startswith("| ")


def _is_list(block: str) -> bool:
    return block.lstrip().startswith("- ")


def _trim_lines(block: str, remaining: int) -> str | None:
    """Cut a table between rows, or a list between items. None if nothing fits."""
    lines = block.split("\n")
    if _is_table(block):
        # Caption (if any), header row and its separator are kept together.
        head = 3 if lines[0].startswith("**") else 2
        marker = "(table truncated)"
    else:
        head = 0
        marker = "- ..."
    kept = lines[:head]
    used = sum(len(line.split()) for line in kept)
    for line in lines[head:]:
        n = len(line.split())
        if used + n > remaining:
            break
        kept.append(line)
        used += n
    if len(kept) <= head:
        return None
    if len(kept) < len(lines):
        kept.append(marker)
    return "\n".join(kept)


def _trim_blocks(blocks: list[str], budget: int) -> tuple[str, bool]:
    """Keep blocks in order up to `budget` words, cutting each KIND sensibly.

    A generic paragraph trimmer treats a 1,800-word staging table as one
    paragraph with no sentence boundaries, so it is either kept whole or cut at
    an arbitrary point mid-row. Tables are cut between rows (caption and header
    kept), lists between items, prose between sentences.
    """
    kept: list[str] = []
    used = 0
    for block in blocks:
        words = len(block.split())
        remaining = budget - used
        if words <= remaining:
            kept.append(block)
            used += words
            continue
        if _is_table(block) or _is_list(block):
            partial = _trim_lines(block, remaining)
            if partial:
                kept.append(partial)
        elif remaining >= 30:
            text, _ = _trim_paragraphs(block, remaining)
            # _trim_paragraphs always admits the first sentence whole, so one
            # long sentence can overshoot the share. A hard word cap keeps the
            # budget a real ceiling.
            words_kept = text.split()
            if len(words_kept) > remaining:
                text = " ".join(words_kept[:remaining]) + " ..."
            if text.strip():
                kept.append(text)
        _drop_orphaned_lead_in(kept)
        return "\n\n".join(kept), True
    return "\n\n".join(kept), False


def _drop_orphaned_lead_in(kept: list[str]) -> None:
    """Never end on "...include:" once the list it introduces was cut.

    MEASURED MISATTRIBUTION. On the NSCLC professional page the first-line
    options list did not fit its share, so it was dropped - but the sentence
    introducing it ("Treatment options for patients with newly diagnosed stage
    IV ... include:") was kept. The next thing in the index was the SECOND-line
    list, and the model attached second-line drugs to newly diagnosed disease,
    citing a real block. A lead-in promising a list that is not there is worse
    than no lead-in, so it goes when its list goes.
    """
    while kept and kept[-1].rstrip().endswith(":"):
        kept.pop()


def _fit(items: list, budget: int) -> tuple[list, bool]:
    """Water-fill `budget` across one level of items, recursing into sections."""
    units: list = []
    for item in items:
        if isinstance(item, str) and units and isinstance(units[-1], list):
            units[-1].append(item)
        elif isinstance(item, str):
            units.append([item])
        else:
            units.append(item)

    demands = [
        u.word_count() if isinstance(u, PDQSection) else sum(len(t.split()) for t in u)
        for u in units
    ]
    shares = _allocate(demands, budget)
    fitted: list = []
    truncated = False
    for unit, demand, share in zip(units, demands, shares):
        if share < demand:
            truncated = True
        if isinstance(unit, PDQSection):
            # The minimum exists to avoid a heading over one clipped sentence.
            # A section that fits WHOLE in its share is not clipped, however
            # small: colon's 38-word "Cellular Classification" was once dropped
            # by applying the rule without this condition.
            if share < MIN_SUBSECTION_WORDS and share < demand:
                continue
            fitted.append(trim_section(unit, share))
        else:
            if share <= 0:
                continue
            text, cut = _trim_blocks(unit, share)
            truncated |= cut
            if text.strip():
                fitted.append(text)
    return fitted, truncated


def _has_content(items: list) -> bool:
    return any(
        isinstance(i, str) or (isinstance(i, PDQSection) and _has_content(i.items))
        for i in items
    )


def trim_section(section: PDQSection, budget: int) -> PDQSection:
    """Trim one section to `budget`, never returning a heading with no body.

    STARVATION. Water-filling a deep hierarchy splits a share at every level. On
    the breast page, "Systemic Therapy for Stages I, II, and III" divides among
    six subsections and each of those among its own; at the deepest level every
    share fell under MIN_SUBSECTION_WORDS, so "Stages I, II, and III
    HER2-Positive Breast Cancer" was dropped whole, along with the HR-positive
    and triple-negative subsections. Those are exactly the sections a question
    about a biomarker subtype needs. When the fair split would leave a section
    empty, its whole share goes to its first unit instead: one subsection in
    depth beats several headings with nothing under them.
    """
    body_budget = max(budget - len(section.heading.split()), 0)
    items, _ = _fit(section.items, body_budget)
    if not _has_content(items) and section.items:
        first = section.items[0]
        if isinstance(first, PDQSection):
            sub = trim_section(first, body_budget)
            items = [sub] if _has_content(sub.items) else []
        else:
            # The first UNIT, not the first item: the whole leading run of text
            # blocks. Passing only the first block once kept "Treatment options
            # for newly diagnosed stage IV ... include:" and never looked at the
            # list it introduces - the orphan behind the NSCLC misattribution.
            run: list[str] = []
            for item in section.items:
                if isinstance(item, PDQSection):
                    break
                run.append(item)
            text, _ = _trim_blocks(run, body_budget)
            items = [text] if text.strip() else []
    return PDQSection(level=section.level, heading=section.heading, items=items)


def _rendered_words(sections: list[PDQSection]) -> int:
    out: list[str] = []
    for section in sections:
        _render(section, out)
    return len(" ".join(out).split())


def trim_document(doc: PDQDocument, max_words: int) -> tuple[list[PDQSection], bool]:
    """Trim to `max_words`, spending as much of the budget as possible.

    Each unit is cut at a natural boundary, which always lands at or below its
    share, and a subsection whose share is too small is dropped whole. Both
    leave budget unspent, and nothing redistributes it: the first version
    rendered 2,552 words of a 4,500-word budget. So the INTERNAL budget is
    searched (bisection) for the largest value whose rendered output still fits
    `max_words`. Deterministic, and never over the real budget.
    """
    if doc.word_count() <= max_words:
        return list(doc.sections), False

    def attempt(internal: int) -> list[PDQSection]:
        fitted, _ = _fit(list(doc.sections), internal)
        return [s for s in fitted if isinstance(s, PDQSection)]

    # Headings, the fallback in trim_section and the minimum-size rule mean an
    # internal budget of exactly max_words can render above OR below it, so the
    # search brackets both sides.
    low, high = max(max_words // 4, 50), max_words * 4
    best = attempt(low)
    if _rendered_words(best) > max_words:
        return best, True
    for _ in range(14):
        mid = (low + high) // 2
        candidate = attempt(mid)
        if _rendered_words(candidate) <= max_words:
            best, low = candidate, mid
        else:
            high = mid
    return best, True


# Deepest level rendered as a real markdown heading. Anything below becomes a
# bold lead-in paragraph inside its parent.
#
# WHY. The chunker never crosses a heading, which is right for content-sized
# sections and wrong for the slivers the budget leaves at h4/h5: the first
# build made 837 chunks, median 85 tokens, 32% under 60 - each a 40-word excerpt
# too thin to rank or to answer from. Capping headings at h3 keeps the structure
# readable while letting a chunk hold a whole h3 section.
MAX_HEADING_LEVEL = 3


def _render(section: PDQSection, out: list[str]) -> None:
    body = [i for i in section.items if isinstance(i, str)]
    subs = [i for i in section.items if isinstance(i, PDQSection)]
    if not body and not subs:
        return
    if section.level > MAX_HEADING_LEVEL:
        out.append(f"**{section.heading.rstrip('.')}.**")
    else:
        out.append(f"{'#' * section.level} {section.heading}")
    out.append("")
    for item in section.items:
        if isinstance(item, PDQSection):
            _render(item, out)
        else:
            out.append(item)
            out.append("")


def to_markdown_document(doc: PDQDocument, max_words: int) -> str:
    sections, truncated = trim_document(doc, max_words)
    body: list[str] = []
    for section in sections:
        _render(section, body)

    kept = [s.heading for s in sections]
    header = [f"# {doc.title}", "", f"> Source: {doc.url}"]
    if doc.source_kind == "nci_page":
        header += [
            "> NCI cancer.gov patient pages, plain language. NOT a PDQ summary: NCI",
            "> retired its PDQ breast cancer patient summaries and replaced them with",
            "> these pages, which its PDQ index now links to. Public domain (U.S.",
            "> Government work).",
        ]
        header += [f"> Page: {u}" for u in doc.page_urls]
        if doc.updated:
            header.append(f"> Pages last updated: {doc.updated}.")
    else:
        header.append(
            f"> NCI PDQ(R) cancer information summary, {doc.version} version. Public "
            "domain (U.S. Government work); PDQ is a registered trademark of NCI."
        )
        if doc.board:
            header.append(f"> Maintained by the {doc.board}.")
        if doc.updated:
            header.append(f"> PDQ last updated: {doc.updated}.")
    header.append(
        "> Curated excerpt: "
        + (f"water-filled to ~{max_words} words across {len(kept)} sections"
           if truncated else f"all {len(kept)} content sections kept")
        + ". Citations, reference lists, figures and trial listings removed."
        " Not medical advice."
    )
    markdown = "\n".join(header + ["", ""] + body).rstrip() + "\n"
    # Navigation lines (`Go to Patient Version`, `Other PDQ summaries ...`,
    # `Learn more about ...`) and headings left with no body.
    from .corpus_repair import repair_markdown

    return repair_markdown(markdown)


# --------------------------------------------------------------------------
# NCI cancer.gov plain-language pages (NOT PDQ)
# --------------------------------------------------------------------------
# NCI has retired every PDQ breast cancer PATIENT summary - treatment, screening,
# prevention, male breast cancer, breast cancer during pregnancy: each patient
# URL 301-redirects to a plain-language cancer.gov page, and NCI's own PDQ
# indexes link to those pages in the patient slot. They are the same publisher
# and public domain, but they are not PDQ, so they are parsed here, combined
# into one patient document, and labelled "NOT a PDQ summary" in its header.
# The template differs from PDQ (intro-text block, "On This Page" nav, body
# <section class="cgdp-article-body__section"> headed by <h2>), but its parts
# are the same kind the PDQ walker already handles.
def _shift(section: PDQSection, by: int) -> PDQSection:
    return PDQSection(
        level=section.level + by,
        heading=section.heading,
        items=[_shift(i, by) if isinstance(i, PDQSection) else i for i in section.items],
    )


def parse_nci_article(page: str) -> tuple[str, str, list]:
    """(title, updated, items) for one cancer.gov article page."""
    root = parse_html(page)
    h1 = next((n for n in root.iter() if n.tag == "h1"), None)
    title = inline_text(h1) if h1 else "NCI page"
    match = re.search(r"<time[^>]*>([^<]+)</time>", page)
    updated = unescape(match.group(1)).strip() if match else ""
    article = next((n for n in root.iter() if n.tag == "article"), root)

    items: list = []
    for node in article.iter():
        if "cgdp-field-intro-text" in node.classes():
            _collect(node, None, items, {})
            break
    for node in article.iter():
        # Matched by CLASS, not tag: multi-section pages use <section>, but a
        # single-section page ("What Is Breast Cancer?") uses <div> for the same
        # body block - matching on the tag silently dropped that whole page.
        if "cgdp-article-body__section" not in node.classes():
            continue
        section = build_section(node)
        if section is not None:
            items.append(section)
        else:
            # A body section with no heading of its own is intro-level prose.
            _collect(node, None, items, {})
    return title, updated, items


def combine_nci_pages(pages: list[tuple[str, str]], title: str, hub_url: str) -> PDQDocument:
    """Combine several cancer.gov pages into one patient document.

    `pages` is [(url, html)]. Each page becomes an h2 section titled with the
    page's own title; its sections drop one level beneath it.
    """
    sections: list[PDQSection] = []
    dates: list[str] = []
    for _url, html_text in pages:
        page_title, updated, items = parse_nci_article(html_text)
        if updated:
            dates.append(updated)
        shifted = [_shift(i, 1) if isinstance(i, PDQSection) else i for i in items]
        if shifted:
            sections.append(PDQSection(level=2, heading=page_title, items=shifted))
    return PDQDocument(
        title=title, url=hub_url, version="patient",
        updated="; ".join(dict.fromkeys(dates)), board="",
        sections=sections, source_kind="nci_page",
        page_urls=[u for u, _ in pages],
    )
