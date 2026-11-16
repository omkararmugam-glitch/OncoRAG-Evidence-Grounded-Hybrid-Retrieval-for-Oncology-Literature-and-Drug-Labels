"""
Build the clinical glossary: one entry per term, defined ONLY by a sentence
that appears verbatim in a cited corpus chunk.

Nothing here is written from model memory. For every term the script:

  1. takes the candidate defining chunks found by
     scripts/extract_glossary_candidates.py (evaluation/results/
     glossary_candidates.json), plain-reader tiers first;
  2. cuts the ONE sentence of that chunk that matches definitional phrasing
     for the term, from the chunk text itself;
  3. refuses the entry unless that sentence is a verbatim substring of the
     chunk's stored text;
  4. applies the curated rulings in `docs/reference/glossary_clinical_rulings.json`:
       - `reject`: a term whose pattern-matched sentence was read and is not a
         definition (listed with the reason);
       - `curated`: a verbatim clause chosen by hand from a named chunk for
         one of the 14 previously undefined terms.

A term with no accepted sentence has status `no_definition_available`; it is
kept in the output so the UI can say so and link the retrieved passages.

Outputs
  docs/reference/glossary_clinical.json      entries the API serves
  evaluation/results/glossary_status.md      every term, its chunk, its status

The rulings file is a human review by the author of this change, not an
independent clinical review; the status file says so.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402

ROOT = CONFIG.project_root
CANDIDATES = ROOT / "evaluation" / "results" / "glossary_candidates.json"
RULINGS = ROOT / "docs" / "reference" / "glossary_clinical_rulings.json"
OUT_JSON = ROOT / "docs" / "reference" / "glossary_clinical.json"
OUT_MD = ROOT / "evaluation" / "results" / "glossary_status.md"

PREVIOUSLY_UNDEFINED = (
    "ECOG performance status", "measurable residual disease", "double-blind",
    "contraindication", "p-value", "RP2D", "CD3", "CD8", "CD34", "CD45",
    "CDK4", "IDH1", "IgG1", "AUC0",
)

TEMPLATES = (
    r"{t}\s+(?:is|are)\s+(?:a|an|the)\b",
    r"{t}\s+(?:is|are)\s+(?:defined|measured|used|given|called)\b",
    r"{t}\s*[,(]\s*(?:also\s+(?:called|known as)|or)\b",
    r"{t}\s+(?:refers? to|means?|describes?)\b",
    r"(?:called|known as|termed)\s+{t}\b",
    r"{t}\s*:\s+[A-Z]",
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9*(\[])")


def load_chunk_texts(wanted: set[str]) -> dict[str, dict]:
    path = CONFIG.index_dir / "chunk_metadata.json"
    chunks = json.loads(path.read_text(encoding="utf-8"))["chunks"]
    return {c["chunk_id"]: c for c in chunks if c["chunk_id"] in wanted}


def sentence_defining(term: str, text: str) -> str | None:
    """The single sentence of `text` matching definitional phrasing for `term`."""
    escaped = re.escape(term)
    flat = re.sub(r"\s+", " ", text)
    for template in TEMPLATES:
        match = re.search(template.format(t=escaped), flat, re.IGNORECASE)
        if not match:
            continue
        for sentence in SENTENCE_SPLIT.split(flat):
            if match.group(0) in sentence:
                return sentence.strip()
    return None


def verbatim(sentence: str, chunk_text: str) -> bool:
    return re.sub(r"\s+", " ", sentence) in re.sub(r"\s+", " ", chunk_text)


def main() -> int:
    rows = json.loads(CANDIDATES.read_text(encoding="utf-8"))["rows"]
    rulings = json.loads(RULINGS.read_text(encoding="utf-8")) if RULINGS.exists() else {
        "reject": {}, "curated": {}}
    accept: dict[str, dict] = rulings.get("accept", {})
    stage_note: str = rulings.get("stage_note", "")
    curated: dict[str, dict] = rulings.get("curated", {})

    wanted = {d["chunk_id"] for r in rows for d in r["definitions"]}
    wanted |= {v["chunk_id"] for v in curated.values()}
    chunks = load_chunk_texts(wanted)

    entries: list[dict] = []
    for row in rows:
        term = row["term"]
        entry = {"id": re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-"),
                 "term": term, "kind": row["kind"], "documents": row["documents"],
                 "status": "no_definition_available", "definition": None,
                 "chunk_id": None, "tier": None, "title": None, "note": ""}
        if row["kind"] == "stage":
            entry["note"] = stage_note
        elif term in curated:
            pass  # handled below
        else:
            for found in row["definitions"]:
                chunk = chunks.get(found["chunk_id"])
                if not chunk:
                    continue
                if term not in accept:
                    continue
                sentence = sentence_defining(term, chunk["text"])
                trim = accept[term].get("trim")
                if trim:
                    if not verbatim(trim, chunk["text"]):
                        continue   # this candidate chunk is not the one the ruling read
                    sentence = trim
                    sentence_ok = True
                else:
                    sentence_ok = sentence is not None
                if sentence_ok and verbatim(sentence, chunk["text"]) and len(sentence) <= 420:
                    entry.update(status="defined", definition=sentence,
                                 chunk_id=chunk["chunk_id"], tier=chunk["source_tier"],
                                 title=chunk["title"], note="pattern-matched sentence")
                    break
            else:
                entry["note"] = ("pattern-matched sentence read and not a definition"
                                 if term not in accept else "accepted sentence not found")
        entries.append(entry)

    by_term = {e["term"]: e for e in entries}
    for term, spec in curated.items():
        chunk = chunks.get(spec["chunk_id"])
        quote = spec["quote"]
        if not chunk or not verbatim(quote, chunk["text"]):
            raise SystemExit(f"curated quote for {term!r} is not verbatim in {spec['chunk_id']}")
        entry = by_term.get(term)
        if entry is None:
            entry = {"id": re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-"),
                     "term": term, "kind": spec.get("kind", "term"), "documents": None,
                     "status": "", "definition": None, "chunk_id": None, "tier": None,
                     "title": None, "note": ""}
            entries.append(entry)
            by_term[term] = entry
        entry.update(status="defined", definition=quote, chunk_id=chunk["chunk_id"],
                     tier=chunk["source_tier"], title=chunk["title"],
                     note="curated verbatim clause: " + spec.get("why", ""))

    for term in PREVIOUSLY_UNDEFINED:
        if term not in by_term:
            entries.append({"id": re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-"),
                            "term": term, "kind": "term", "documents": None,
                            "status": "no_definition_available", "definition": None,
                            "chunk_id": None, "tier": None, "title": None,
                            "note": "no chunk defines this term"})
            by_term[term] = entries[-1]

    OUT_JSON.write_text(json.dumps({"terms": entries}, indent=2, ensure_ascii=False),
                        encoding="utf-8")

    defined = [e for e in entries if e["status"] == "defined"]
    undefined = [e for e in entries if e["status"] != "defined"]
    prev = [by_term[t] for t in PREVIOUSLY_UNDEFINED]
    lines = [
        "# Clinical glossary status",
        "",
        "Generated by `scripts/build_clinical_glossary.py`. A term is defined only "
        "when a sentence or clause of a corpus chunk, verbatim, says what it is. "
        "No definition is written from model memory.",
        "",
        "**Review caveat.** The pattern match found each sentence and the rulings file "
        "`docs/reference/glossary_clinical_rulings.json` records what was rejected or "
        "chosen by hand. That reading was done by the author of this change, not by an "
        "independent clinical expert.",
        "",
        f"- Terms listed: {len(entries)}",
        f"- Defined from a corpus chunk: {len(defined)}",
        f"- No definition available: {len(undefined)}",
        "",
        "## The 14 previously undefined terms",
        "",
        "| Term | Status | Source chunk | Note |",
        "|---|---|---|---|",
    ]
    for e in prev:
        lines.append(f"| {e['term']} | {e['status'].replace('_', ' ')} | "
                     f"{('`' + e['chunk_id'] + '`') if e['chunk_id'] else 'none'} | {e['note']} |")
    lines += ["", "## Every term", "",
              "| Term | Kind | Status | Source chunk | Definition (verbatim) |",
              "|---|---|---|---|---|"]
    for e in sorted(entries, key=lambda x: x["term"].lower()):
        d = (e["definition"] or "").replace("|", "\\|")
        lines.append(f"| {e['term']} | {e['kind']} | {e['status'].replace('_', ' ')} | "
                     f"{('`' + e['chunk_id'] + '`') if e['chunk_id'] else 'none'} | {d} |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"defined {len(defined)}, undefined {len(undefined)}")
    for t in PREVIOUSLY_UNDEFINED:
        print(f"  {t}: {by_term[t]['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
