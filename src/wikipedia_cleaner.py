"""
Wikitext -> clean markdown.

Wikipedia is deliberately the messiest tier in this knowledge base. Where the
patient-facing and clinical-reference documents are hand-written in a clean,
predictable structure, a real Wikipedia article arrives as ~140 KB of wikitext
containing infobox templates, citation markup, image captions, navigation
boxes, HTML fragments and maintenance tags. Roughly half of it is not prose at
all.

Cleaning it is the point: it demonstrates that the ingestion pipeline can absorb
a genuinely untidy source without the retrieval architecture changing. The
cleaned output is written to data/documents/wikipedia_general/ as ordinary
markdown, so ingestion, chunking, embedding, FAISS, BM25 and RRF never learn
that this tier exists.

WHY NOT REGEX ALONE
-------------------
The single most important detail here is that `{{...}}` templates and `[[...]]`
links NEST, and nested structures are not a regular language - a regex like
`\\{\\{.*?\\}\\}` stops at the FIRST closing braces, so on

    {{Infobox | image = [[File:x.jpg|thumb|{{nowrap|caption}}]] }}

it removes up to the inner `}}` and leaves ` }}` plus a mangled caption behind.
Those fragments then get embedded and indexed as if they were prose. So braces
and brackets are removed with an explicit depth-counting scanner
(`_strip_balanced`), not a regex.
"""

from __future__ import annotations

import html
import re

# Sections that carry no prose worth retrieving. Everything from the first of
# these headings to the end of the article is dropped.
DROP_SECTIONS = {
    "see also", "references", "external links", "further reading", "notes",
    "citations", "bibliography", "sources", "footnotes", "works cited",
    "explanatory notes", "general references", "external sources",
}

# Namespaced links that are media/metadata rather than text.
_MEDIA_PREFIXES = ("file:", "image:", "category:", "media:", "thumb|")

_HEADING_RE = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$", re.MULTILINE)


def _strip_balanced(text: str, open_tok: str, close_tok: str,
                    keep: callable | None = None) -> str:
    """Remove balanced open/close regions, honouring nesting.

    Args:
        keep: optional predicate over the region's inner text. If it returns a
            string, that string replaces the region instead of deleting it.
            Used to turn [[Article|label]] into "label" while still deleting
            [[File:...]] outright.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    olen, clen = len(open_tok), len(close_tok)

    while i < n:
        if text.startswith(open_tok, i):
            depth = 1
            j = i + olen
            while j < n and depth:
                if text.startswith(open_tok, j):
                    depth += 1
                    j += olen
                elif text.startswith(close_tok, j):
                    depth -= 1
                    j += clen
                else:
                    j += 1
            if depth:            # unterminated: drop the remainder, it is broken
                break
            inner = text[i + olen : j - clen]
            if keep is not None:
                replacement = keep(inner)
                if replacement is not None:
                    out.append(replacement)
            i = j
        else:
            out.append(text[i])
            i += 1

    return "".join(out)


def _link_replacement(inner: str) -> str | None:
    """[[Article|label]] -> label, [[Article]] -> Article, [[File:...]] -> gone."""
    lowered = inner.strip().lower()
    if lowered.startswith(_MEDIA_PREFIXES):
        return None
    # A piped link shows the text after the LAST pipe.
    return inner.split("|")[-1].strip()


def strip_refs(text: str) -> str:
    """Remove <ref>...</ref>, self-closing refs, and <references/> blocks."""
    text = re.sub(r"<ref[^>/]*/\s*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<ref[^>]*>.*?</ref\s*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<references[^>]*>.*?</references\s*>", "", text,
                  flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<references[^>]*/?>", "", text, flags=re.IGNORECASE)
    return text


def strip_tables(text: str) -> str:
    """Remove wiki tables {| ... |}, which nest for tables inside cells."""
    return _strip_balanced(text, "{|", "|}")


def strip_templates(text: str) -> str:
    """Remove {{...}} templates, honouring nesting (infoboxes nest heavily)."""
    return _strip_balanced(text, "{{", "}}")


def convert_links(text: str) -> str:
    """Resolve [[wiki links]] to their display text and drop media links."""
    text = _strip_balanced(text, "[[", "]]", keep=_link_replacement)
    # External links: [https://example.com Label] -> Label; bare URL -> removed.
    text = re.sub(r"\[(?:https?|ftp)://[^\s\]]+\s+([^\]]+)\]", r"\1", text)
    text = re.sub(r"\[(?:https?|ftp)://[^\s\]]+\]", "", text)
    return text


def strip_formatting(text: str) -> str:
    """Remove bold/italic quotes, HTML tags, comments and entities."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    # Elements whose CONTENT should go too, not just the tags.
    for tag in ("gallery", "table", "math", "score", "timeline", "imagemap", "syntaxhighlight"):
        text = re.sub(rf"<{tag}[^>]*>.*?</{tag}\s*>", "", text,
                      flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", "", text)          # remaining tags, keep their text
    # Order matters: five quotes (bold italic) before three, before two.
    text = re.sub(r"'''''(.+?)'''''", r"\1", text)
    text = re.sub(r"'''(.+?)'''", r"\1", text)
    text = re.sub(r"''(.+?)''", r"\1", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ").replace("​", "")
    return text


def convert_headings(text: str) -> str:
    """== Heading == -> ## Heading, preserving depth.

    Wikipedia's level-2 heading is its top section heading, and the article
    title is the H1, so the mapping is one-to-one with this project's markdown
    convention.
    """
    def replace(match: re.Match) -> str:
        level = len(match.group(1))
        return f"\n{'#' * level} {match.group(2).strip()}\n"

    return _HEADING_RE.sub(replace, text)


def drop_trailing_sections(text: str) -> str:
    """Cut the article at the first References/See also/External links heading."""
    lines = text.split("\n")
    for index, line in enumerate(lines):
        match = re.match(r"^#{2,6}\s+(.+?)\s*$", line)
        if match and match.group(1).strip().lower() in DROP_SECTIONS:
            return "\n".join(lines[:index])
    return text


def normalise_lists(text: str) -> str:
    """Convert wiki list markers to markdown.

    MUST run BEFORE convert_headings. Wikipedia numbered lists and markdown
    headings both start a line with '#', so once headings have been rewritten as
    '## Heading' this function can no longer tell them apart and would rewrite
    them as '1. Heading'. That silently destroys every heading, which in turn
    breaks section-dropping and section-boundary truncation downstream - both of
    which fail open, producing a full-length article with its References section
    still attached and no error anywhere.
    """
    lines: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if re.match(r"^[*#:;]+\s*$", stripped):          # empty list bullet
            continue
        if re.match(r"^={2,6}\s", stripped):             # heading: leave for later
            lines.append(stripped)
            continue
        stripped = re.sub(r"^\*+\s*", "- ", stripped)    # * item  -> - item
        stripped = re.sub(r"^#+\s*", "1. ", stripped)    # # item  -> 1. item
        stripped = re.sub(r"^[:;]+\s*", "", stripped)    # indent / definition
        stripped = re.sub(r"^[|!].*$", "", stripped)     # orphan table row/header
        stripped = re.sub(r"[ \t]{2,}", " ", stripped)
        lines.append(stripped)
    return "\n".join(lines)


def collapse_whitespace(text: str) -> str:
    """Drop residue lines and collapse the blank space cleaning leaves behind."""
    kept: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        # Keep headings and real prose; drop lines that are only punctuation,
        # which is what unbalanced markup leaves behind.
        if stripped and re.fullmatch(r"[\|\}\{\]\[!*:;=,.'\"\-–—\s]*", stripped):
            continue
        kept.append(stripped)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def clean_wikitext(wikitext: str) -> str:
    """Full pipeline: raw wikitext -> clean markdown body.

    Order matters, and every step below is placed where it is for a reason:

      refs/comments first  - they can contain braces that would confuse the
                             balanced scanners
      tables before templates - table cells hold templates
      links after templates   - template arguments hold links
      LISTS BEFORE HEADINGS   - both use '#' at line start; see normalise_lists
      drop sections after headings - it matches on '## Heading'
    """
    text = re.sub(r"<!--.*?-->", "", wikitext, flags=re.DOTALL)
    text = strip_refs(text)
    text = strip_tables(text)
    # `46{{nbsp}}million`, `0.2{{nbs}}ng/mL`: a no-break-space TEMPLATE is a
    # space. Dropped with the other templates it fused the number and its unit
    # (`46million`, `0.2ng/mL`). `{{nbs}}` is a real typo in the source and means
    # the same thing.
    text = re.sub(r"\{\{\s*(?:nbsp|nbs|thinsp)\s*\}\}", " ", text, flags=re.IGNORECASE)
    # `{{snd}}` / `{{spnd}}` are SPACED en dashes ("cancer{{snd}}more frequently"
    # means "cancer - more frequently"); dropped, they fused the words either side.
    text = re.sub(r"\{\{\s*(?:snd|spnd|spaced ndash|spaced en dash)\s*\}\}", " – ", text, flags=re.IGNORECASE)
    text = strip_templates(text)
    text = convert_links(text)
    text = strip_formatting(text)
    text = normalise_lists(text)
    text = convert_headings(text)
    text = drop_trailing_sections(text)
    text = collapse_whitespace(text)
    return text


def truncate_to_words(text: str, max_words: int) -> tuple[str, bool]:
    """Trim to a word budget, cutting only at a section boundary.

    Curation, not laziness: a full Wikipedia article would contribute several
    hundred chunks on its own and swamp the other two tiers, and FAISS
    IndexFlatIP with exact search is only the right choice at small scale.
    Cutting at a heading keeps every retained section complete.
    """
    if len(text.split()) <= max_words:
        return text, False

    kept: list[str] = []
    words = 0
    # Split into (heading, body) blocks so a section is kept whole or not at all.
    # Empty blocks are filtered out: when the text begins with a heading the
    # split yields a leading '' which would otherwise count as "something kept",
    # so the first real section would then be rejected for exceeding the budget
    # and the function would return an empty document.
    blocks = [b for b in re.split(r"(?m)^(?=#{2,6}\s)", text) if b.strip()]
    for block in blocks:
        block_words = len(block.split())
        if kept and words + block_words > max_words:
            break
        kept.append(block)
        words += block_words

    return "".join(kept).strip(), True


_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


def drop_sentences(text: str, patterns: tuple[str, ...]) -> tuple[str, list[str]]:
    """Remove every sentence matching any pattern; return (text, removed).

    For topic scoping below the document level. A cancer article is still a
    cancer article with one off-topic sentence in it, so filtering whole
    documents cannot catch that sentence - measured on the oncology corpus,
    "Chemotherapy" carried chemotherapy for rheumatoid arthritis and lupus, and
    "Radiation therapy" carried radiation for trigeminal neuralgia and keloids.
    Headings, list items and table rows are never touched; only prose.
    """
    if not patterns:
        return text, []
    compiled = [re.compile(p, re.IGNORECASE) for p in patterns]
    removed: list[str] = []
    out_lines: list[str] = []
    for line in text.split("\n"):
        if not line.strip() or line.lstrip().startswith(("#", "-", "*", "|", ">")):
            out_lines.append(line)
            continue
        kept = []
        for sentence in _SENTENCE_BOUNDARY_RE.split(line):
            if any(c.search(sentence) for c in compiled):
                removed.append(sentence.strip())
            else:
                kept.append(sentence)
        out_lines.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)), removed


def to_markdown_document(
    title: str, url: str, wikitext: str, max_words: int, revision_id: int | None = None,
    sentence_filters: tuple[str, ...] = (),
    removed_sink: list[str] | None = None,
) -> str:
    """Produce the final markdown file, with a provenance header.

    The `> Source:` line is parsed back out by ingestion.py into the chunk's
    source_url, so a Wikipedia citation can point at the real article.

    `sentence_filters` drops off-topic sentences BEFORE the word budget, so the
    words they free go to on-topic content. What was removed is appended to
    `removed_sink` when given, so the caller can report it.
    """
    cleaned, removed = drop_sentences(clean_wikitext(wikitext), sentence_filters)
    if removed_sink is not None:
        removed_sink.extend(removed)
    body, truncated = truncate_to_words(cleaned, max_words)

    header = [
        f"# {title}",
        "",
        f"> Source: {url}",
        "> Text adapted from Wikipedia (CC BY-SA 4.0), cleaned from wikitext for",
        "> the ClinicalRAG demo. Not medical advice.",
    ]
    if revision_id:
        header.append(f"> Wikipedia revision id: {revision_id}")
    if truncated:
        header.append(
            f"> Curated excerpt: leading sections only, trimmed to ~{max_words} words."
        )
    header.append("")

    from .corpus_repair import repair_markdown

    return repair_markdown("\n".join(header) + "\n" + body + "\n")
