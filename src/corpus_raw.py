"""
Locate the RAW download behind a cleaned document, and reduce it to words.

WHY THIS EXISTS. Invariant 2 of the data-quality work is "after a cleaner
change, every word of the new text exists in the raw text". That can only be
checked if the raw text can be found again. Raw downloads live in
data/cache/<source>/ under keys each fetcher chose (`spl__<setid>`,
`ft__<pmcid>`, `revision__<id>`, a search-result page for trials and
MedlinePlus, an HTML file for PDQ). This module knows each key scheme.

Nothing here parses for meaning: it only turns markup into a bag of words so
two texts can be compared word for word. A document whose raw text cannot be
located is reported as such and is never counted as preserved.
"""

from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from .config import CONFIG

CACHE = Path(CONFIG.project_root) / "data" / "cache"
BASE_NCI = "https://www.cancer.gov"

# A tag starts with `<` or `</` and a LETTER. `<2 weeks ... >5` and `< 1,500` are
# comparisons in clinical text, not markup; the looser pattern deleted the text between them.
_TAG = re.compile(r"</?[A-Za-z][^<>]{0,400}>")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_SCRIPT = re.compile(r"\s*<(sup|sub)>\s*([0-9+\-−]{1,3})\s*</\1>\s*")
_WIKI_LINK = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")
_WIKI = re.compile(r"\]\]|\[\[|'''|''")
_ATTR = re.compile(r'="([^"<>]{2,200})"')


def words(text: str) -> list[str]:
    """Lower-cased alphanumeric tokens. Markup syntax has no letters, so it drops out."""
    return [w.lower() for w in _WORD.findall(text)]


def _key_path(source: str, key: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)[:120]
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return CACHE / source / digest[:2] / f"{safe}.{digest[:8]}.gz"


def read_cached(source: str, key: str) -> bytes | None:
    path = _key_path(source, key)
    if not path.exists():
        return None
    try:
        return gzip.decompress(path.read_bytes())
    except (OSError, gzip.BadGzipFile):
        return None


def strip_markup(raw: str) -> str:
    """Markup removed, each tag replaced by a space (for reading)."""
    return html.unescape(_TAG.sub(" ", raw))


def strip_markup_joined(raw: str) -> str:
    """Markup removed with NO replacement, so `H<sub>2</sub>O` becomes `H2O`."""
    return html.unescape(_TAG.sub("", raw))


def raw_word_set(raw: str) -> set[str]:
    """Every word the raw text can be read as: tags-as-space UNION tags-removed.

    A cleaner may legitimately join across an inline tag (`m<sup>2</sup>` ->
    `m2`) or keep a space; both readings are the raw text, so a cleaned word
    found in either exists in the raw.
    """
    found = set(words(strip_markup(raw))) | set(words(strip_markup_joined(raw)))
    # `m\n   <sup>2</sup>intravenously`: the source's pretty-printing whitespace
    # sits between the unit and its exponent. Read with that whitespace collapsed
    # and a space put after the tag, it is `m2 intravenously` - the form the
    # cleaner writes - so `m2` exists in the raw text under this reading.
    found |= set(words(strip_markup(_SCRIPT.sub(lambda m: m.group(2).strip() + " ", raw))))
    # Raw typed `mg/m 2` with no tag: the repaired `m2` is that text with the stray
    # space closed.
    found |= set(words(strip_markup(re.sub(r"(/\s*m)\s+([23])(?!\d)", r"\1\2", raw))))
    # Wikitext links `[[target|shown]]` read as their shown text, then joined, so two
    # adjacent links (`[[a|non]][[b|epithelial]]`) form the word the cleaner writes.
    found |= set(words(_WIKI_LINK.sub(r"\1", strip_markup_joined(raw))))
    # Wikitext: `[[enzyme]]s` is cleaned to `enzymes`; reading the raw with the
    # link brackets and quote marks removed joins it the same way.
    found |= set(words(_WIKI.sub("", strip_markup_joined(raw))))
    # Entities that the raw leaves encoded (`&lt;`) and the cleaned text keeps
    # encoded too: read the raw WITHOUT decoding them as well.
    found |= set(words(_TAG.sub(" ", raw)))
    # Attribute values are raw text too: SPL section titles live in
    # `displayName="..."`, which a tag-stripper throws away.
    for value in _ATTR.findall(raw):
        found.update(words(html.unescape(value)))
    return found


def _decode(blob: bytes) -> str:
    return blob.decode("utf-8", errors="replace")


def flatten_strings(node) -> str:
    """Every string leaf of a JSON value, space-separated (never `json.dumps`,
    whose `\n` escapes would glue a letter onto the next word)."""
    out: list[str] = []

    def walk(value) -> None:
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            out.append(str(value))   # enrollment counts and the like are raw text too
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(node)
    return " ".join(out)


@lru_cache(maxsize=1)
def _trial_index() -> dict[str, str]:
    """NCT id -> the study's JSON text, from every cached search page."""
    out: dict[str, str] = {}
    for path in (CACHE / "clinicaltrials").rglob("*.gz"):
        try:
            payload = json.loads(gzip.decompress(path.read_bytes()))
        except (OSError, ValueError):
            continue
        for study in payload.get("studies", []):
            nct = (study.get("protocolSection", {}).get("identificationModule", {}) or {}).get("nctId")
            if nct:
                out[nct] = flatten_strings(study)
    return out


@lru_cache(maxsize=1)
def _medlineplus_index() -> dict[str, str]:
    """Topic URL -> the <document> element text, from every cached search page."""
    out: dict[str, str] = {}
    pattern = re.compile(r'<document[^>]*url="([^"]+)"[^>]*>(.*?)</document>', re.S)
    for path in (CACHE / "medlineplus").rglob("*.gz"):
        try:
            text = _decode(gzip.decompress(path.read_bytes()))
        except (OSError, gzip.BadGzipFile):
            continue
        for url, body in pattern.findall(text):
            out.setdefault(url, "")
            out[url] += " " + body
    return out


def _pdq_catalog_key(path: str) -> str | None:
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "fetch_pdq_catalog", Path(CONFIG.project_root) / "scripts" / "fetch_pdq_catalog.py")
        module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(module)  # type: ignore[union-attr]
        return module.cache_key_for(path)
    except Exception:  # noqa: BLE001
        return None


@lru_cache(maxsize=1)
def _pdq_key_fn():
    return _pdq_catalog_key


def canonical_source(source: str) -> str:
    """`europepmc_s3` and friends are batches of one source."""
    return re.sub(r"_s\d+$", "", source)


def locate_raw(source: str, row: dict) -> tuple[str | None, str]:
    """Return (raw text WITH its markup, how it was found) or (None, why not)."""
    source = canonical_source(source)
    try:
        if source == "dailymed":
            blob = read_cached("dailymed", f"spl__{row.get('set_id')}")
            return (_decode(blob), "spl") if blob else (None, "no spl cache entry")
        if source == "europepmc":
            blob = read_cached("europepmc", f"ft__{row.get('pmcid')}")
            return (_decode(blob), "ft") if blob else (None, "no ft cache entry")
        if source == "wikipedia":
            blob = read_cached("wikipedia", f"revision__{row.get('revision_id')}")
            if not blob:
                return None, "no revision cache entry"
            payload = json.loads(_decode(blob))
            return html.unescape(flatten_strings(payload)), "revision"
        if source == "clinicaltrials":
            text = _trial_index().get(row.get("nct_id", ""))
            return (text, "trial page") if text else (None, "nct id not in cached pages")
        if source == "medlineplus":
            text = _medlineplus_index().get(row.get("url", ""))
            return (text, "search page") if text else (None, "url not in cached searches")
        if source == "pdq_catalog":
            url = row.get("url", "")
            path = url.replace(BASE_NCI, "")
            key = _pdq_key_fn()(path)
            blob = read_cached("pdq_catalog", key) if key else None
            return (_decode(blob), "html") if blob else (None, "no html cache entry")
    except Exception as exc:  # noqa: BLE001
        return None, f"locator error: {type(exc).__name__}"
    return None, f"no locator for source {source!r}"


def iter_manifest_rows() -> Iterator[tuple[str, dict]]:
    manifests = Path(CONFIG.project_root) / "data" / "manifests"
    for path in sorted(manifests.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rows = payload.get("documents") if isinstance(payload, dict) else payload
        for row in rows or []:
            if isinstance(row, dict) and row.get("document_id"):
                yield path.stem, row
