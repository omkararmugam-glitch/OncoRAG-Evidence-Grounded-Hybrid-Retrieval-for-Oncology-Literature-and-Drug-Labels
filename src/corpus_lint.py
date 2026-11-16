"""
corpus_lint: one detector per defect class, run over EVERY indexed document and
chunk. Report-only: nothing here edits a document.

A detector returns `Hit`s. A class result carries counts per tier, per source
and per document plus examples, so a fix can be aimed at the source that
produces the defect instead of at one question that exposed it.

Classes (a-j follow the brief):
  a boilerplate   b encoding   c unit_spacing   d dashes      e word_damage
  f duplicates    g structure  h metadata       i truncation   j overlap
  p preservation  (cleaned words that do not exist in the raw text; the one
                   class whose findings stop everything else)
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .answer_verifier import drugs_in, stages_in, symbols
from .config import CONFIG
from .corpus_raw import canonical_source, iter_manifest_rows, locate_raw, raw_word_set, words

DOCS = Path(CONFIG.documents_dir)
ARCHIVE = CONFIG.archive_dir_name


# --------------------------------------------------------------------------
# Corpus loading
# --------------------------------------------------------------------------
@dataclass
class Doc:
    doc_id: str
    tier: str
    source: str
    path: Path
    text: str
    body: str            # without the provenance header and the H1
    header: str
    title: str
    row: dict | None


@dataclass
class Hit:
    cls: str
    kind: str
    doc_id: str
    tier: str
    source: str
    example: str
    chunk_id: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class ClassResult:
    name: str
    description: str
    hits: list[Hit] = field(default_factory=list)
    notes: dict = field(default_factory=dict)

    def by(self, attr: str) -> Counter:
        return Counter(getattr(h, attr) for h in self.hits)

    def docs(self) -> int:
        return len({h.doc_id for h in self.hits})


def split_header(text: str) -> tuple[str, str, str]:
    """(title, header lines, body). A long title may wrap onto further lines."""
    lines = text.split("\n")
    title = ""
    i = 0
    if lines and lines[0].startswith("# "):
        parts = [lines[0][2:].strip()]
        i = 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(">"):
            parts.append(lines[i].strip())
            i += 1
        title = " ".join(parts)
    header: list[str] = []
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith(">")):
        if lines[i].startswith(">"):
            header.append(lines[i])
        i += 1
    return title, "\n".join(header), "\n".join(lines[i:])


def load_manifest() -> dict[str, tuple[str, dict]]:
    out: dict[str, tuple[str, dict]] = {}
    for stem, row in iter_manifest_rows():
        # Later manifests (re-fetches) override earlier ones for the same id.
        out[row["document_id"]] = (canonical_source(row.get("source") or stem.split("__")[-1]), row)
    return out


def load_docs(limit: int | None = None) -> list[Doc]:
    manifest = load_manifest()
    docs: list[Doc] = []
    for path in sorted(DOCS.rglob("*.md")):
        rel = path.relative_to(DOCS).as_posix()
        if rel.split("/", 1)[0] == ARCHIVE:
            continue                      # archived documents are not indexed
        doc_id = rel[:-3]
        text = path.read_text(encoding="utf-8")
        title, header, body = split_header(text)
        source, row = manifest.get(doc_id, ("unknown", None))
        docs.append(Doc(doc_id, rel.split("/", 1)[0], source, path, text, body, header, title, row))
        if limit and len(docs) >= limit:
            break
    return docs


def load_chunks() -> list[dict]:
    path = Path(CONFIG.metadata_path)
    return json.loads(path.read_text(encoding="utf-8"))["chunks"]


@dataclass
class Corpus:
    docs: list[Doc]
    chunks: list[dict]
    source_of: dict[str, str]

    @classmethod
    def load(cls, limit: int | None = None, with_chunks: bool = True) -> "Corpus":
        docs = load_docs(limit)
        chunks = load_chunks() if with_chunks else []
        if limit:
            keep = {d.doc_id for d in docs}
            chunks = [c for c in chunks if c["document_id"] in keep]
        return cls(docs, chunks, {d.doc_id: d.source for d in docs})

    def denominators(self) -> dict:
        d: dict = {"docs_by_tier": Counter(), "docs_by_source": Counter(),
                   "chunks_by_tier": Counter(), "chunks_by_source": Counter()}
        for doc in self.docs:
            d["docs_by_tier"][doc.tier] += 1
            d["docs_by_source"][doc.source] += 1
        for c in self.chunks:
            d["chunks_by_tier"][c["source_tier"]] += 1
            d["chunks_by_source"][self.source_of.get(c["document_id"], "unknown")] += 1
        return d


def snippet(text: str, start: int, end: int, pad: int = 60) -> str:
    a, b = max(0, start - pad), min(len(text), end + pad)
    return ("…" if a else "") + text[a:b].replace("\n", "⏎") + ("…" if b < len(text) else "")


def _hit(cls: str, kind: str, doc: Doc, text: str, m: re.Match, **extra) -> Hit:
    extra.setdefault("match", m.group(0)[:200])
    return Hit(cls, kind, doc.doc_id, doc.tier, doc.source, snippet(text, m.start(), m.end()), extra=extra)


# --------------------------------------------------------------------------
# a) boilerplate
# --------------------------------------------------------------------------
BOILERPLATE_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("learn_more", re.compile(r"^\W*learn more about\b.*$", re.I | re.M)),
    ("read_more", re.compile(r"^\W*read more\b.*$", re.I | re.M)),
    ("last_updated", re.compile(r"^\W*(?:page )?last (?:updated|reviewed)\b.*$", re.I | re.M)),
    ("related_line", re.compile(r"^\W*related (?:pages|topics|links|information)\b.*$", re.I | re.M)),
    ("share_print", re.compile(r"^\W*(?:share|print|email|tweet|facebook)\W*$", re.I | re.M)),
    ("nci_banner", re.compile(r"NIH: National Cancer Institute", re.I)),
    ("source_line", re.compile(r"^\W*source:\s", re.I | re.M)),
    ("cookie_nav", re.compile(r"\b(?:cookie[s]?\b.{0,40}(?:accept|policy|consent)|skip to (?:main )?content|site navigation)", re.I)),
    ("go_to_version", re.compile(r"^\W*go to (?:health professional|patient) version\W*$", re.I | re.M)),
    ("other_pdq_summaries", re.compile(r"other pdq summaries (?:containing|on)\b", re.I)),
    ("pdq_contact_us", re.compile(r"\bplease contact us\b", re.I)),
]

_CLAIM_WORDS = re.compile(r"\d")


def _norm_unit(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*_`#>\-]+", " ", s)).strip().lower()


def body_units(body: str) -> list[str]:
    """Lines and sentences of a body, markdown stripped, headings excluded."""
    units: list[str] = []
    for line in body.split("\n"):
        if not line.strip() or line.lstrip().startswith("#") or line.lstrip().startswith("|"):
            continue
        clean = _norm_unit(line)
        if len(clean) < 12:
            continue
        units.append(clean)
        for sent in re.split(r"(?<=[.!?])\s+", clean):
            if 12 <= len(sent) <= 300 and sent != clean:
                units.append(sent)
    return units


def boilerplate_frequency(corpus: Corpus, min_docs: int = 20) -> list[dict]:
    """Lines/sentences repeated in >= min_docs documents of ONE source with no claim."""
    df: dict[tuple[str, str], set[str]] = defaultdict(set)
    for doc in corpus.docs:
        for unit in set(body_units(doc.body)):
            df[(doc.source, unit)].add(doc.doc_id)
    rows = []
    for (source, unit), ids in df.items():
        if len(ids) < min_docs:
            continue
        claim = bool(_CLAIM_WORDS.search(unit)) or bool(drugs_in(unit)) or bool(symbols(unit)) or bool(stages_in(unit))
        rows.append({"source": source, "unit": unit, "documents": len(ids), "carries_claim_signal": claim,
                     "example_doc": sorted(ids)[0]})
    rows.sort(key=lambda r: (-r["documents"], r["source"]))
    return rows


def detect_boilerplate(corpus: Corpus) -> ClassResult:
    res = ClassResult("boilerplate", "link/footer/navigation text and repeated no-claim lines")
    for doc in corpus.docs:
        for kind, pattern in BOILERPLATE_PATTERNS:
            for m in pattern.finditer(doc.body):
                # Boilerplate is text that carries NO claim. A matching line that names a
                # stage, a drug, a gene or a number is content and is never removed, so it
                # is not reported either (the repair and the lint apply the same guard).
                line_start = doc.body.rfind("\n", 0, m.start()) + 1
                line_end = doc.body.find("\n", m.end())
                line = doc.body[line_start: line_end if line_end != -1 else len(doc.body)]
                if carries_claim(line):
                    continue
                res.hits.append(_hit("boilerplate", kind, doc, doc.body, m))
    candidates = boilerplate_frequency(corpus)
    res.notes["frequency_candidates"] = [c for c in candidates if not c["carries_claim_signal"]]
    res.notes["frequency_candidates_with_claim_signal"] = [c for c in candidates if c["carries_claim_signal"]][:60]
    return res


# --------------------------------------------------------------------------
# b) encoding damage
# --------------------------------------------------------------------------
MOJIBAKE = re.compile(
    r"(?:Â[²°±µ³ ·¼½¾®©]|â€[™œ\x9d“”˜¢¦]|â€“|â€”|â€\x9d|Ã[©¨¶¼¤±¡ª³º ]|ï»¿|Ã¢â‚¬)")
REPLACEMENT = re.compile("�")
QMARK_RUN = re.compile(r"(?<=[\d.])\?{2,}|(?<=\s)\?{3,}(?=\s)")
HTML_ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|nbsp|#\d{2,5}|#x[0-9a-fA-F]{2,4});")
LIGATURE = re.compile("[ﬀ-ﬆ]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
ASCII_COMPARATOR = re.compile(r"(?<![<>=!\w])(?:>=|<=)(?!=)")


def detect_encoding(corpus: Corpus) -> ClassResult:
    res = ClassResult("encoding", "mojibake, U+FFFD, lost-symbol question marks, entities, ligatures, control characters")
    checks = [("mojibake", MOJIBAKE), ("replacement_char", REPLACEMENT), ("question_mark_run", QMARK_RUN),
              ("html_entity", HTML_ENTITY), ("ligature", LIGATURE), ("control_char", CONTROL)]
    ascii_comparators = 0
    for doc in corpus.docs:
        for kind, pattern in checks:
            for m in pattern.finditer(doc.body):
                res.hits.append(_hit("encoding", kind, doc, doc.body, m))
        ascii_comparators += len(ASCII_COMPARATOR.findall(doc.body))
    # Hand labels: 0 of 11 flagged `>=` / `<=` were damage. The registry writes its
    # comparisons that way. Counted for information, never reported as a defect.
    res.notes["ascii_comparators_informational_not_damage"] = ascii_comparators
    return res


# --------------------------------------------------------------------------
# c) unit and symbol spacing
# --------------------------------------------------------------------------
UNITS_NEXT = re.compile(r"^\s*(?:mg|mcg|µg|μg|ng|g|kg|mL|ml|L|Gy|cGy|mm|cm|%|mmol|IU|U)\b")
UNIT_SPACING = [
    ("lost_superscript_m2", re.compile(r"(?:\b(?:mg|g|mcg|µg|μg|mL|ml|ng|kg|IU|U)/m|\bm) ?(?<=\s)(?:2|3)(?=[A-Za-z\s.,;)])|(?:mg|g|mcg|µg|μg|mL|ml|ng|kg)/m [23]\b")),
    ("lost_superscript_m2_glued", re.compile(r"/m [23](?=[A-Za-z]{3,})")),
    ("lost_exponent_10", re.compile(r"\b10 [3-9]\s?/\s?(?:L|µL|μL|mm)\b")),
    ("micro_split", re.compile(r"[µμ] (?:g|L|m|mol)\b")),
    ("unit_line_start", re.compile(r"(?m)^\s*(?:Gy|cGy|mg|mL|mcg)\b")),
    ("number_unit_double_space", re.compile(r"\d  +(?:mg|mL|Gy|cGy|kg|mcg)\b")),
]


def detect_unit_spacing(corpus: Corpus) -> ClassResult:
    res = ClassResult("unit_spacing", "lost superscripts, split units, number-unit separation, chunk-boundary splits")
    for doc in corpus.docs:
        for kind, pattern in UNIT_SPACING:
            for m in pattern.finditer(doc.body):
                res.hits.append(_hit("unit_spacing", kind, doc, doc.body, m))
    # Wikipedia: a no-break space between a number and its unit was dropped, not
    # replaced, so `4.0 ng/mL` became `4.0ng/mL`. Confirmed against the raw wikitext.
    glue = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(ng|mg|µg|mcg|kg|mL|ml|mm|cm|km|million|billion|px)")
    for doc in corpus.docs:
        if doc.source != "wikipedia" or doc.row is None:
            continue
        found = list(glue.finditer(doc.body))
        if not found:
            continue
        raw, _ = locate_raw(doc.source, doc.row)
        raw = raw or ""
        for m in found:
            if re.search(re.escape(m.group(1)) + r"(?:&nbsp;|\{\{nbs(?:p)?\}\}|\{\{thinsp\}\}| | |\{\{nowrap\|)+\s*" + re.escape(m.group(2)), raw):
                res.hits.append(_hit("unit_spacing", "nbsp_dropped_number_unit_fused", doc, doc.body, m))
    prev = None
    for c in corpus.chunks:
        if (prev and prev["document_id"] == c["document_id"]
                and re.search(r"\d[\d.,]*\s*$", prev["text"]) and UNITS_NEXT.match(c["text"])):
            res.hits.append(Hit("unit_spacing", "boundary_number_unit_split", c["document_id"], c["source_tier"],
                                corpus.source_of.get(c["document_id"], "unknown"),
                                prev["text"][-40:].replace("\n", "⏎") + " ‖ " + c["text"][:30].replace("\n", "⏎"),
                                chunk_id=c["chunk_id"]))
        prev = c
    return res


# --------------------------------------------------------------------------
# d) dash and space variants
# --------------------------------------------------------------------------
VARIANT_CHARS = {"‐": "hyphen U+2010", "‑": "non-breaking hyphen", "‒": "figure dash",
                 "–": "en dash", "—": "em dash", "−": "minus sign",
                 " ": "no-break space", " ": "narrow no-break space", " ": "thin space"}
RANGE_HYPHEN = re.compile(r"\d-\d")
RANGE_EN = re.compile(r"\d–\d")


def detect_dashes(corpus: Corpus) -> ClassResult:
    res = ClassResult("dashes", "dash/hyphen/space variants; documents mixing range dashes")
    char_counts: Counter = Counter()
    per_source: dict[str, Counter] = defaultdict(Counter)
    for doc in corpus.docs:
        for ch, name in VARIANT_CHARS.items():
            n = doc.body.count(ch)
            if n:
                char_counts[name] += n
                per_source[doc.source][name] += n
        if RANGE_HYPHEN.search(doc.body) and RANGE_EN.search(doc.body):
            m = RANGE_EN.search(doc.body)
            res.hits.append(_hit("dashes", "mixed_range_dashes", doc, doc.body, m))
        for ch in ("‑", "‒", "‐", " "):
            m = re.search(re.escape(ch), doc.body)
            if m:
                res.hits.append(_hit("dashes", f"rare_{VARIANT_CHARS[ch].replace(' ', '_')}", doc, doc.body, m))
    res.notes["character_counts"] = dict(char_counts)
    res.notes["per_source"] = {s: dict(c) for s, c in per_source.items()}
    return res


# --------------------------------------------------------------------------
# e) word damage
# --------------------------------------------------------------------------
HYPH_BREAK = re.compile(r"\b[a-z]{3,}-\n\s*[a-z]{3,}\b")
HYPH_SPACE = re.compile(r"\b[a-z]{3,}- [a-z]{3,}\b")
FUSED_CAMEL = re.compile(r"\b[a-z]{4,}[A-Z][a-z]{3,}\b")
DIGIT_GLUE = re.compile(r"(?<=\d)(?:orally|intravenously|daily|twice|once|every)\b")
from .corpus_repair import DANGLING_SEE_RE as DANGLING_XREF  # noqa: E402  one pattern for lint and repair
from .corpus_repair import carries_claim  # noqa: E402
HYPHEN_LINK = re.compile(r"([A-Za-z]{2,6})-\[\[(?:[^\]|]*\|)?([A-Za-z]+)\]\]")
LETTER_SPLIT = re.compile(r"\b(?:th e|wi th|an d|tre atment|pa tient|ca ncer)\b")


def _vocab(corpus: Corpus) -> Counter:
    v: Counter = Counter()
    for doc in corpus.docs:
        v.update(w for w in re.findall(r"[a-z]{3,}", doc.body.lower()))
    return v


def detect_word_damage(corpus: Corpus) -> ClassResult:
    res = ClassResult("word_damage", "line-break hyphenation, fused or split words")
    vocab = _vocab(corpus)
    for doc in corpus.docs:
        text = doc.body
        # DailyMed: cross-reference links were removed and left a dangling fragment.
        for m in DANGLING_XREF.finditer(text):
            res.hits.append(_hit("word_damage", "dangling_cross_reference", doc, text, m))
        # Wikipedia: the hyphen before a link was dropped (`non-[[epithelium|epithelial]]`).
        if doc.source == "wikipedia" and doc.row is not None:
            raw, _ = locate_raw(doc.source, doc.row)
            low = text.lower()
            for m in HYPHEN_LINK.finditer(raw or ""):
                a, b = m.group(1), m.group(2)
                if (a + b).lower() in low and (a + "-" + b).lower() not in low:
                    hit = re.search(re.escape(a + b), text, re.I)
                    if hit:
                        res.hits.append(_hit("word_damage", "hyphen_dropped_before_link", doc, text, hit))
        for kind, pattern in (("hyphen_linebreak", HYPH_BREAK), ("fused_camel", FUSED_CAMEL),
                              ("digit_letter_glue", DIGIT_GLUE), ("letter_split", LETTER_SPLIT)):
            for m in pattern.finditer(text):
                res.hits.append(_hit("word_damage", kind, doc, text, m))
        for m in HYPH_SPACE.finditer(text):
            a, b = m.group(0).split("- ")
            joined = vocab.get(a + b, 0)
            # "treat- ment" is damage only if the joined word is a real, common word
            # and the second half is not itself a word.
            if joined >= 5 and vocab.get(b, 0) < 3:
                res.hits.append(_hit("word_damage", "hyphen_space_split", doc, text, m))
    return res


# --------------------------------------------------------------------------
# f) duplicates
# --------------------------------------------------------------------------
def _norm_words(text: str) -> str:
    return " ".join(words(text))


def detect_duplicates(corpus: Corpus, near: bool = True) -> ClassResult:
    res = ClassResult("duplicates", "repeated sentences/paragraphs inside a document; near-duplicate chunks across documents")
    for doc in corpus.docs:
        seen: dict[str, int] = {}
        for para in re.split(r"\n{2,}", doc.body):
            if para.lstrip().startswith(("#", "|")):
                continue
            for sent in re.split(r"(?<=[.!?])\s+", para):
                key = _norm_words(sent)
                if len(key.split()) >= 8:
                    seen[key] = seen.get(key, 0) + 1
        for key, n in seen.items():
            if n >= 2:
                res.hits.append(Hit("duplicates", "repeated_sentence_in_document", doc.doc_id, doc.tier, doc.source,
                                    f"x{n}: {key[:140]}"))
    exact: dict[str, list[dict]] = defaultdict(list)
    for c in corpus.chunks:
        exact[hashlib.md5(_norm_words(c["text"]).encode()).hexdigest()].append(c)
    groups = [g for g in exact.values() if len(g) > 1 and len({x["document_id"] for x in g}) > 1]
    res.notes["exact_duplicate_chunk_groups"] = len(groups)
    res.notes["exact_duplicate_chunks"] = sum(len(g) for g in groups)
    for g in groups:
        c = g[0]
        res.hits.append(Hit("duplicates", "exact_duplicate_chunk_across_documents", c["document_id"], c["source_tier"],
                            corpus.source_of.get(c["document_id"], "unknown"),
                            f"{len(g)} chunks in {len({x['document_id'] for x in g})} documents: {c['text'][:110]!r}",
                            chunk_id=c["chunk_id"], extra={"members": [x["chunk_id"] for x in g[:6]]}))
    if near:
        res.notes["near_duplicate_pairs"] = near_duplicate_pairs(corpus)
    return res


def near_duplicate_pairs(corpus: Corpus, threshold: float = 0.85, perms: int = 32, bands: int = 8) -> int:
    """Count cross-document chunk pairs whose 5-word shingle Jaccard >= threshold (MinHash LSH)."""
    rng = random.Random(7)
    seeds = [rng.getrandbits(32) for _ in range(perms)]
    rows = perms // bands
    buckets: dict[tuple, list[int]] = defaultdict(list)
    shingle_sets: list[set[int]] = []
    for i, c in enumerate(corpus.chunks):
        w = words(c["text"])
        sh = {hash(" ".join(w[j:j + 5])) & 0xFFFFFFFF for j in range(max(1, len(w) - 4))}
        shingle_sets.append(sh)
        if len(sh) < 8:
            continue
        sig = [min((s ^ seed) * 2654435761 & 0xFFFFFFFF for s in sh) for seed in seeds]
        for b in range(bands):
            buckets[(b, tuple(sig[b * rows:(b + 1) * rows]))].append(i)
    pairs: set[tuple[int, int]] = set()
    for members in buckets.values():
        if 1 < len(members) <= 40:
            for x in range(len(members)):
                for y in range(x + 1, len(members)):
                    a, b = members[x], members[y]
                    if corpus.chunks[a]["document_id"] == corpus.chunks[b]["document_id"]:
                        continue
                    inter = len(shingle_sets[a] & shingle_sets[b])
                    union = len(shingle_sets[a] | shingle_sets[b])
                    if union and inter / union >= threshold:
                        pairs.add((a, b))
    return len(pairs)


# --------------------------------------------------------------------------
# g) structure
# --------------------------------------------------------------------------
HEADING = re.compile(r"^(#{1,6})\s+\S")
MARKER_ONLY = re.compile(r"^\s*(?:[-*+]|\||---+|\*\*|\*\*\*|#+)\s*$")


def _table_blocks(body: str) -> list[list[str]]:
    blocks, cur = [], []
    for line in body.split("\n"):
        if line.lstrip().startswith("|"):
            cur.append(line)
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    return blocks


def detect_structure(corpus: Corpus) -> ClassResult:
    res = ClassResult("structure", "empty sections, orphan markers, ragged or flattened tables, orphan lead-ins")
    tables_checked = 0
    flattened_suspects = 0
    for doc in corpus.docs:
        lines = doc.body.split("\n")
        for i, line in enumerate(lines):
            h = HEADING.match(line)
            if h:
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                nxt = lines[j] if j < len(lines) else ""
                nh = HEADING.match(nxt)
                if j >= len(lines) or (nh and len(nh.group(1)) <= len(h.group(1))):
                    res.hits.append(Hit("structure", "heading_without_content", doc.doc_id, doc.tier, doc.source,
                                        line.strip()[:120]))
            elif MARKER_ONLY.match(line) and line.strip():
                res.hits.append(Hit("structure", "orphan_marker", doc.doc_id, doc.tier, doc.source,
                                    repr(line.strip())))
            elif (len(line) > 250 and len(re.findall(r"\b\d+(?:\.\d+)?\b", line)) >= 10
                    and not line.lstrip().startswith(("|", "-", "*", ">")) and line.count(". ") <= 1):
                # Hand labels: 0 of 10 were tables (prose with many numbers). Counted, not
                # reported; table integrity is tested on real tables instead (ragged_table).
                flattened_suspects += 1
        for block in _table_blocks(doc.body):
            tables_checked += 1
            counts = {len(re.findall(r"(?<!\\)\|", row)) for row in block}
            if len(counts) > 1:
                res.hits.append(Hit("structure", "ragged_table", doc.doc_id, doc.tier, doc.source,
                                    f"{len(block)} rows with column counts {sorted(counts)}: {block[0][:100]}"))
    res.notes["tables_checked"] = tables_checked
    res.notes["long_numeric_lines_informational_precision_0_of_10"] = flattened_suspects
    prev = None
    for c in corpus.chunks:
        text = c["text"].rstrip()
        if prev and prev["document_id"] == c["document_id"]:
            if prev["text"].rstrip().endswith(":") and re.match(r"\s*[-*•]\s", c["text"]):
                res.hits.append(Hit("structure", "orphan_lead_in_at_chunk_end", c["document_id"], c["source_tier"],
                                    corpus.source_of.get(c["document_id"], "unknown"),
                                    prev["text"].rstrip()[-80:].replace("\n", "⏎") + " ‖ " + c["text"][:50].replace("\n", "⏎"),
                                    chunk_id=prev["chunk_id"]))
        if re.search(r"(?m)^#{1,6}\s+[^\n]+\s*$", text) and re.search(r"(?m)^#{1,6}\s+[^\n]+\s*\Z", text):
            res.hits.append(Hit("structure", "heading_at_chunk_end", c["document_id"], c["source_tier"],
                                corpus.source_of.get(c["document_id"], "unknown"), text[-90:].replace("\n", "⏎"),
                                chunk_id=c["chunk_id"]))
        prev = c
    return res


# --------------------------------------------------------------------------
# h) metadata
# --------------------------------------------------------------------------
def source_type_of(doc: Doc) -> str:
    h = doc.header.lower()
    if "not a pdq summary" in h:
        return "nci_non_pdq"
    if "nci pdq(r) cancer information summary" in h:
        return "pdq"
    return "other"


def detect_metadata(corpus: Corpus) -> ClassResult:
    res = ClassResult("metadata", "missing or inconsistent licence, URL, title, tier, cancer type; source type")
    for doc in corpus.docs:
        row = doc.row
        def add(kind: str, example: str) -> None:
            res.hits.append(Hit("metadata", kind, doc.doc_id, doc.tier, doc.source, example))
        if row is None:
            add("no_manifest_row", doc.doc_id)
            continue
        if not row.get("license"):
            add("missing_license", "")
        if not row.get("url"):
            add("missing_url", "")
        if not doc.title:
            add("missing_title", "")
        if not row.get("cancer_type"):
            add("missing_cancer_type", "")
        m = re.search(r"> Source: (\S+)", doc.header)
        if m and row.get("url") and m.group(1).rstrip("/") != row["url"].rstrip("/"):
            add("header_url_differs_from_manifest", f"{m.group(1)} vs {row['url']}")
        header = doc.header.lower()
        if doc.tier == "patient_facing" and "health professional version" in header:
            add("tier_header_mismatch", "patient_facing document whose header says health professional")
        if doc.tier == "clinical_reference" and "patient version" in header:
            add("tier_header_mismatch", "clinical_reference document whose header says patient version")
        license_row = (row.get("license") or "").lower()
        if "public domain" in header and license_row and "public domain" not in license_row and "cc0" not in license_row:
            add("licence_header_vs_manifest", f"header says public domain, manifest says {row.get('license')!r}")
        if source_type_of(doc) == "pdq" and "source_type" not in row and "pdq_kind" not in row:
            add("pdq_source_type_not_recorded", "")
        if source_type_of(doc) == "other" and doc.tier in ("patient_facing", "clinical_reference") and doc.source in ("pdq", "pdq_catalog"):
            add("source_type_unclear", doc.header[:100])
    return res


# --------------------------------------------------------------------------
# i) truncation
# --------------------------------------------------------------------------
# A heading, a table row, or a list item (marker followed by a space; a numbered item).
# `**12.3 Pharmacokinetics.**` starts with `*` but is bold text, NOT a list marker: the
# first version treated it as one and so never flagged a chunk that really was cut off.
_STRUCTURAL_LINE = re.compile(r"(?:#|\||[-*+>]\s|\d+[.)]\s)")
TERMINAL = tuple(".!?)]\"'”’*:;%") + ("…",)


def _last_prose_line(body: str) -> str:
    for line in reversed(body.rstrip().split("\n")):
        if line.strip():
            return line.rstrip()
    return ""


def detect_truncation(corpus: Corpus) -> ClassResult:
    res = ClassResult("truncation", "documents or chunks ending mid-sentence")
    for doc in corpus.docs:
        last = _last_prose_line(doc.body)
        stripped = last.lstrip()
        if not last or _STRUCTURAL_LINE.match(stripped):
            continue
        if not last.endswith(TERMINAL) and not re.search(r"[.!?][\"')\]]*\s*$", last):
            res.hits.append(Hit("truncation", "document_ends_mid_sentence", doc.doc_id, doc.tier, doc.source,
                                "…" + last[-110:]))
    for c in corpus.chunks:
        text = c["text"].rstrip()
        last = text.split("\n")[-1].rstrip()
        stripped = last.lstrip()
        if not last or _STRUCTURAL_LINE.match(stripped) or last.endswith(TERMINAL):
            continue
        res.hits.append(Hit("truncation", "chunk_ends_mid_sentence", c["document_id"], c["source_tier"],
                            corpus.source_of.get(c["document_id"], "unknown"), "…" + last[-110:],
                            chunk_id=c["chunk_id"]))
    return res


# --------------------------------------------------------------------------
# k) classes found by the Part 8 discovery sweep (report-only)
# --------------------------------------------------------------------------
_BARE_ELLIPSIS_ITEM = re.compile(r"^[ \t]*[-*][ \t]*(?:\.\.\.|\u2026)[ \t]*$", re.M)
_TABLE_TRUNCATED = re.compile(r"^\(table truncated\)\s*$", re.M)
_SPANNING_DUP = re.compile(r"\|[ \t]*([^|\n]{3,}?)[ \t]*\|[ \t]*\1[ \t]*\|")


def detect_budget_trim(corpus: Corpus) -> ClassResult:
    """List items or table rows that the PDQ cleaner's per-document word budget
    cut off, leaving a `- ...` or `(table truncated)` marker. The marker is honest
    (the reader can see content is missing), but the omitted items never reach the
    index. Raising the budget changes the corpus size and is a decision, not a
    repair: this class is REPORT-ONLY."""
    res = ClassResult("budget_trim", "list items / table rows dropped by the per-document word budget (marker left)")
    for doc in corpus.docs:
        for kind, rx in (("list_cut_to_ellipsis", _BARE_ELLIPSIS_ITEM), ("table_truncated", _TABLE_TRUNCATED)):
            for m in rx.finditer(doc.body):
                res.hits.append(_hit("budget_trim", kind, doc, doc.body, m))
    return res


_EMPTY_BRACKETS = re.compile(r"\(\s*[,;]?\s*\)|\[\s*\]")


def detect_empty_brackets(corpus: Corpus) -> ClassResult:
    """`()`, `(,)` or `[]` with nothing inside: what is left when a template, code or
    cross-reference inside the brackets was removed (ICD-O codes, IPA, an enrolment
    type). No word is involved, so deleting the empty pair would be lossless, but it is
    not applied yet: it needs a re-clean and a rebuild, which Part 6 does once."""
    res = ClassResult("empty_brackets", "brackets left empty after a template or reference was removed")
    for doc in corpus.docs:
        for m in _EMPTY_BRACKETS.finditer(doc.body):
            res.hits.append(_hit("empty_brackets", "empty_pair", doc, doc.body, m))
    return res


def detect_table_spanning_cells(corpus: Corpus) -> ClassResult:
    """A cell that spans several columns in the source is written once per column
    (`| MDS with ... | MDS with ... |`). No word is altered, but each repeated cell is
    counted again by search and shown again to the reader. Removing the copies would
    change the column count, so this class is REPORT-ONLY."""
    res = ClassResult("table_spanning_cells", "a spanning table cell repeated once per column")
    for doc in corpus.docs:
        for m in _SPANNING_DUP.finditer(doc.body):
            res.hits.append(_hit("table_spanning_cells", "adjacent_identical_cells", doc, doc.body, m))
    return res


# --------------------------------------------------------------------------
# j) parent/child overlap (measure only)
# --------------------------------------------------------------------------
def detect_overlap(corpus: Corpus, threshold: float = 0.60) -> ClassResult:
    res = ClassResult("overlap", "chunks of one document sharing more than 60% of their words (measure only)")
    by_doc: dict[str, list[dict]] = defaultdict(list)
    for c in corpus.chunks:
        by_doc[c["document_id"]].append(c)
    pairs = 0
    adjacent = 0
    for doc_id, chunks in by_doc.items():
        sets = [set(words(c["text"])) for c in chunks]
        for i in range(len(chunks)):
            if len(sets[i]) < 12:
                continue
            for j in range(i + 1, len(chunks)):
                if len(sets[j]) < 12:
                    continue
                inter = len(sets[i] & sets[j])
                if inter / min(len(sets[i]), len(sets[j])) > threshold:
                    pairs += 1
                    if j == i + 1:
                        adjacent += 1
                    res.hits.append(Hit("overlap", "adjacent_pair" if j == i + 1 else "distant_pair", doc_id,
                                        chunks[i]["source_tier"], corpus.source_of.get(doc_id, "unknown"),
                                        f"{chunks[i]['chunk_id'].split('::')[1]} & {chunks[j]['chunk_id'].split('::')[1]}: "
                                        f"{inter / min(len(sets[i]), len(sets[j])):.2f}",
                                        chunk_id=chunks[i]["chunk_id"]))
    res.notes["pairs"] = pairs
    res.notes["adjacent_pairs"] = adjacent
    return res


# --------------------------------------------------------------------------
# p) content-word preservation (the STOP class)
# --------------------------------------------------------------------------
CLEANER_MODULES = {"dailymed": "dailymed_cleaner", "europepmc": "pmc_cleaner", "clinicaltrials": "trials_cleaner",
                   "wikipedia": "wikipedia_cleaner", "medlineplus": "medlineplus_cleaner",
                   "pdq_catalog": "pdq_cleaner", "pdq": "pdq_cleaner"}


def cleaner_vocabulary(source: str) -> set[str]:
    """Words the cleaner itself AUTHORS: every string literal in its source
    (section-code names, field labels, headings, f-string fragments). Taken from
    the code's syntax tree, so the approved list cannot drift from what the
    cleaner can actually write."""
    import ast
    import importlib

    name = CLEANER_MODULES.get(source)
    if not name:
        return set()
    module = importlib.import_module(f"src.{name}")
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.update(words(node.value))
    return found


def preservation(corpus: Corpus, template_share: float = 0.05) -> ClassResult:
    """Words in the cleaned body that do not exist anywhere in the raw text.

    Cleaner-authored template words (headings and labels the cleaner writes
    itself) are inserted in many documents of a source by design; a word
    inserted in >= `template_share` of a source's located documents is
    reported as template vocabulary, for review, and everything else is a
    suspect insertion.
    """
    res = ClassResult("preservation", "cleaned words absent from the raw text (inserted or altered)")
    per_doc: dict[str, set[str]] = {}
    authored: dict[str, set[str]] = {}
    located: Counter = Counter()
    not_located: Counter = Counter()
    reasons: Counter = Counter()
    doc_by_id = {d.doc_id: d for d in corpus.docs}
    for doc in corpus.docs:
        if doc.row is None:
            not_located[doc.source] += 1
            reasons["no manifest row"] += 1
            continue
        raw, how = locate_raw(doc.source, doc.row)
        if raw is None:
            not_located[doc.source] += 1
            reasons[f"{doc.source}: {how}"] += 1
            continue
        located[doc.source] += 1
        raw_words = raw_word_set(raw)
        per_doc[doc.doc_id] = {w for w in words(doc.body) if w not in raw_words}
    inserted_in: dict[str, Counter] = defaultdict(Counter)
    for doc_id, ws in per_doc.items():
        for w in ws:
            inserted_in[doc_by_id[doc_id].source][w] += 1
    template: dict[str, set[str]] = {}
    for source, counter in inserted_in.items():
        template[source] = {w for w, n in counter.items() if n >= max(3, template_share * located[source])}
    for doc_id, ws in per_doc.items():
        doc = doc_by_id[doc_id]
        approved = template.get(doc.source, set()) | authored.setdefault(doc.source, cleaner_vocabulary(doc.source))
        suspects = sorted(w for w in ws if w not in approved)
        if suspects:
            res.hits.append(Hit("preservation", "suspect_inserted_words", doc.doc_id, doc.tier, doc.source,
                                " ".join(suspects[:12]), extra={"count": len(suspects), "words": suspects[:40]}))
    res.notes.update({
        "located_by_source": dict(located), "not_located_by_source": dict(not_located),
        "not_located_reasons": dict(reasons),
        "template_vocabulary": {s: sorted(v)[:80] for s, v in template.items()},
        "template_vocabulary_sizes": {s: len(v) for s, v in template.items()},
    })
    return res


DETECTORS: dict[str, Callable[[Corpus], ClassResult]] = {
    "boilerplate": detect_boilerplate, "encoding": detect_encoding, "unit_spacing": detect_unit_spacing,
    "dashes": detect_dashes, "word_damage": detect_word_damage, "duplicates": detect_duplicates,
    "structure": detect_structure, "metadata": detect_metadata, "truncation": detect_truncation,
    "overlap": detect_overlap, "budget_trim": detect_budget_trim,
    "table_spanning_cells": detect_table_spanning_cells,
    "empty_brackets": detect_empty_brackets, "preservation": preservation,
}


def run_all(corpus: Corpus, only: Iterable[str] | None = None) -> dict[str, ClassResult]:
    names = list(only) if only else list(DETECTORS)
    return {n: DETECTORS[n](corpus) for n in names}
