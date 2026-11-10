"""
Part 2: find the clinical terms a reader is most likely to get stuck on, and
the corpus chunk that defines each one.

WHY THE CANDIDATES COME FROM THE CORPUS AND NOT FROM A LIST I WRITE
-------------------------------------------------------------------
A glossary written from memory covers the terms I think are hard. A glossary
seeded by frequency covers the terms that actually appear in front of a reader,
which is a different set: `ECOG`, `HR-positive` and `measurable residual
disease` are everywhere in this corpus and in none of my first drafts.

EVERY DEFINITION MUST TRACE TO A CHUNK. Part 2 is explicit - "no uncited
definitions" - so a candidate is only useful if the corpus actually explains
it somewhere. This script therefore reports two different things per term:

  frequency      how often a reader will meet it (document frequency)
  defining chunk a chunk where the corpus DEFINES it, found by looking for
                 definitional phrasing near the term, preferring the tiers
                 written for a general reader

A term with high frequency and no defining chunk is the most important row in
the output: it is common, and the corpus never explains it. Those are reported
in their own section rather than dropped, because the honest options are to
write the definition from a cited external source or to leave the term
unmarked, and that is the reviewer's call rather than mine.

THE SEPARATE GLOSSARY FILE, and why. `docs/reference/glossary.yml` holds the
SYSTEM vocabulary - chunk, RRF, reranker, relevance gate - whose definitions
trace to the code and whose numbers are build-time placeholders. Clinical
definitions trace to a corpus chunk instead, and mixing the two would put a
clinical definition under the reference build's placeholder rules, which
resolve from `src/config.py`. One file per provenance rule, and the reason is
recorded in both.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.oncology_drugs import ALL_DRUGS, DRUG_GROUP_OF  # noqa: E402

RESULTS = CONFIG.project_root / "evaluation" / "results"
INDEX_DIR = CONFIG.project_root / "data" / "indexes"

# Tiers written for a general reader. A definition from one of these is more
# useful at Medium depth than the same fact from a drug label.
PLAIN_TIERS = ("patient_facing", "wikipedia_general")

# Statistical and trial vocabulary. Hand-listed because these are the terms a
# reader meets as a PHRASE rather than as a token, so frequency counting over
# words cannot find them.
STATISTICAL_TERMS: tuple[tuple[str, str], ...] = (
    ("hazard ratio", r"\bhazard ratios?\b|\bHR[,:]? \d"),
    ("confidence interval", r"\b(?:95%\s*)?confidence intervals?\b|\b95% CI\b"),
    ("p-value", r"\b[pP]\s*[<>=]\s*0?\.\d+|\bp-values?\b"),
    ("overall survival", r"\boverall survival\b|\bOS\b(?= rate| was| of)"),
    ("progression-free survival", r"\bprogression[- ]free survival\b|\bPFS\b"),
    ("disease-free survival", r"\bdisease[- ]free survival\b|\bDFS\b"),
    ("objective response rate", r"\bobjective response rate\b|\bORR\b"),
    ("complete remission", r"\bcomplete remission\b|\bcomplete response\b"),
    ("partial response", r"\bpartial response\b|\bpartial remission\b"),
    ("median", r"\bmedian\b"),
    ("randomized", r"\brandomi[sz]ed\b"),
    ("double-blind", r"\bdouble[- ]blind(?:ed)?\b"),
    ("placebo", r"\bplacebo\b"),
    ("ECOG performance status", r"\bECOG\b|\bperformance status\b"),
    ("measurable residual disease", r"\bmeasurable residual disease\b|\bMRD\b"),
    ("eligibility criteria", r"\beligibility criteria\b|\binclusion criteria\b"),
    ("adverse reaction", r"\badverse (?:reactions?|events?)\b"),
    ("contraindication", r"\bcontraindicat(?:ion|ed)\b"),
    ("neoadjuvant", r"\bneoadjuvant\b"),
    ("adjuvant", r"\badjuvant\b"),
    ("metastatic", r"\bmetastatic\b|\bmetastas[ei]s\b"),
    ("refractory", r"\brefractory\b"),
    ("relapsed", r"\brelapsed?\b"),
    ("histology", r"\bhistolog(?:y|ical)\b"),
    ("biomarker", r"\bbiomarkers?\b"),
    ("mutation", r"\bmutations?\b"),
    ("grade", r"\bGrade [1-5]\b"),
)

# Biomarkers and gene symbols: letters-then-digits, or a known receptor form.
_SYMBOL_RE = re.compile(r"\b(?:[A-Z][A-Za-z]{1,6}\d{1,3}[A-Za-z]?|BRAF|KRAS|NRAS|EGFR|ALK|ROS1|RET|MET|PD-L1|PD-1|CTLA-4|IDH1|IDH2|FLT3|NPM1|TP53|BRCA1|BRCA2|MSI-H|dMMR|TMB)\b")

# Stage expressions.
_STAGE_RE = re.compile(r"\bstage\s+(?:0|I{1,3}V?|IV)(?:[A-C])?\b", re.IGNORECASE)

# Definitional phrasing. A chunk matching one of these near the term is a
# chunk where the corpus EXPLAINS it rather than merely using it.
_DEFINITION_TEMPLATES = (
    r"{t}\s+(?:is|are)\s+(?:a|an|the)\b",
    r"{t}\s+(?:is|are)\s+(?:defined|measured|used|given|called)\b",
    r"{t}\s*[,(]\s*(?:also\s+(?:called|known as)|or)\b",
    r"{t}\s+(?:refers? to|means?|describes?)\b",
    r"(?:called|known as|termed)\s+{t}\b",
    r"{t}\s*:\s+[A-Z]",
)

# Terms whose "definition" would be a tautology or whose marking would make
# every sentence a link. Frequency alone cannot exclude these.
_TOO_COMMON = frozenset({
    "cancer", "tumor", "tumour", "treatment", "patient", "patients", "therapy",
    "disease", "study", "studies", "dose", "cell", "cells", "risk",
})


def load_chunks() -> list[dict]:
    path = INDEX_DIR / "chunk_metadata.json"
    if not path.exists():
        raise SystemExit(f"no index metadata at {path}; run scripts/build_index.py")
    return json.loads(path.read_text(encoding="utf-8"))["chunks"]


def defining_chunk(
    term: str, pattern: re.Pattern[str], chunks: list[dict], limit: int = 4
) -> list[dict]:
    """Chunks where the corpus appears to DEFINE the term, best tier first.

    "Appears to" is the honest verb: this is pattern matching, and a reviewer
    reads the quoted sentence before any of it becomes a definition. The
    output carries the sentence precisely so that review is possible.
    """
    escaped = re.escape(term)
    templates = [
        re.compile(t.format(t=escaped), re.IGNORECASE) for t in _DEFINITION_TEMPLATES
    ]
    found: list[dict] = []
    for chunk in chunks:
        text = chunk["text"]
        if not pattern.search(text):
            continue
        for template in templates:
            match = template.search(text)
            if not match:
                continue
            start = max(0, match.start() - 60)
            sentence = re.sub(r"\s+", " ", text[start:match.end() + 260]).strip()
            found.append({
                "chunk_id": chunk["chunk_id"],
                "tier": chunk["source_tier"],
                "document": chunk["document_id"],
                "section": chunk.get("section", ""),
                "quote": sentence,
            })
            break
    # Plain-reader tiers first: a definition a patient summary gives is the
    # one that belongs at Medium depth.
    found.sort(key=lambda row: (row["tier"] not in PLAIN_TIERS, row["chunk_id"]))
    return found[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-documents", type=int, default=12,
                        help="document frequency below which a term is not "
                             "worth marking in an answer")
    parser.add_argument("--top-drugs", type=int, default=40)
    parser.add_argument("--top-symbols", type=int, default=40)
    args = parser.parse_args()

    chunks = load_chunks()
    print(f"scanning {len(chunks):,} chunks ...", flush=True)

    document_frequency: Counter[str] = Counter()
    seen_in_document: dict[str, set[str]] = defaultdict(set)
    patterns: dict[str, re.Pattern[str]] = {}
    kinds: dict[str, str] = {}

    # --- statistical and trial vocabulary --------------------------------
    for term, pattern in STATISTICAL_TERMS:
        patterns[term] = re.compile(pattern)
        kinds[term] = "statistical"

    # --- drugs ----------------------------------------------------------
    for drug in ALL_DRUGS:
        patterns[drug] = re.compile(rf"\b{re.escape(drug)}\b", re.IGNORECASE)
        kinds[drug] = f"drug ({DRUG_GROUP_OF.get(drug, 'unclassified')})"

    # --- one pass over the corpus for the fixed vocabulary ---------------
    symbol_counts: Counter[str] = Counter()
    symbol_documents: dict[str, set[str]] = defaultdict(set)
    stage_documents: dict[str, set[str]] = defaultdict(set)

    for index, chunk in enumerate(chunks, 1):
        text = chunk["text"]
        document = chunk["document_id"]
        for term, pattern in patterns.items():
            if pattern.search(text):
                seen_in_document[term].add(document)
        for symbol in set(_SYMBOL_RE.findall(text)):
            symbol_counts[symbol] += 1
            symbol_documents[symbol].add(document)
        for stage in {m.group(0).title() for m in _STAGE_RE.finditer(text)}:
            stage_documents[stage].add(document)
        if index % 20000 == 0:
            print(f"  {index:,}/{len(chunks):,}", flush=True)

    for term, documents in seen_in_document.items():
        document_frequency[term] = len(documents)

    # Symbols and stages join the same ranking.
    for symbol, documents in symbol_documents.items():
        if symbol.lower() in _TOO_COMMON:
            continue
        document_frequency[symbol] = len(documents)
        patterns[symbol] = re.compile(rf"\b{re.escape(symbol)}\b")
        kinds[symbol] = "biomarker or gene symbol"
    for stage, documents in stage_documents.items():
        document_frequency[stage] = len(documents)
        patterns[stage] = re.compile(rf"\b{re.escape(stage)}\b", re.IGNORECASE)
        kinds[stage] = "stage"

    # --- rank, then look for a defining chunk ---------------------------
    ranked = [
        (term, count) for term, count in document_frequency.most_common()
        if count >= args.min_documents and term.lower() not in _TOO_COMMON
    ]
    # Cap the two open-ended families so the review list stays readable.
    capped: list[tuple[str, int]] = []
    drugs_taken = symbols_taken = 0
    for term, count in ranked:
        kind = kinds[term]
        if kind.startswith("drug"):
            if drugs_taken >= args.top_drugs:
                continue
            drugs_taken += 1
        elif kind == "biomarker or gene symbol":
            if symbols_taken >= args.top_symbols:
                continue
            symbols_taken += 1
        capped.append((term, count))

    print(f"looking for a defining chunk for {len(capped)} terms ...", flush=True)
    rows: list[dict] = []
    for position, (term, count) in enumerate(capped, 1):
        definitions = defining_chunk(term, patterns[term], chunks)
        rows.append({
            "term": term,
            "kind": kinds[term],
            "documents": count,
            "document_share": round(count / 4172, 4),
            "definitions": definitions,
            "has_definition": bool(definitions),
        })
        if position % 25 == 0:
            print(f"  {position}/{len(capped)}", flush=True)

    defined = [r for r in rows if r["has_definition"]]
    undefined = [r for r in rows if not r["has_definition"]]

    payload = {
        "chunks_scanned": len(chunks),
        "min_documents": args.min_documents,
        "candidates": len(rows),
        "with_defining_chunk": len(defined),
        "without_defining_chunk": len(undefined),
        "rows": rows,
    }
    (RESULTS / "glossary_candidates.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Clinical glossary candidates, for review",
        "",
        f"From {len(chunks):,} chunks. A term is listed when it appears in at "
        f"least {args.min_documents} documents, which is the point at which a "
        "reader is likely to meet it.",
        "",
        "**Two sections, and the second is the one that matters.** A term with "
        "a defining chunk can be explained from the corpus, which is what "
        "Part 2 requires. A term with none is common AND unexplained: the "
        "honest options are a definition from a cited external source, or "
        "leaving the term unmarked. That is a reviewer's decision, so those "
        "terms are listed rather than dropped.",
        "",
        "The quoted sentence is what a pattern match found, not a definition. "
        "Read it before accepting the row.",
        "",
        f"## Terms the corpus defines ({len(defined)})",
        "",
        "| Term | Kind | Documents | Tier of the definition | Quoted sentence |",
        "|---|---|---:|---|---|",
    ]
    for row in defined:
        best = row["definitions"][0]
        quote = best["quote"].replace("|", "\\|")[:150]
        lines.append(
            f"| `{row['term']}` | {row['kind']} | {row['documents']:,} | "
            f"`{best['tier']}` | {quote} |"
        )
    lines += [
        "",
        f"## Common, and the corpus never defines them ({len(undefined)})",
        "",
        "| Term | Kind | Documents |",
        "|---|---|---:|",
    ]
    for row in undefined:
        lines.append(f"| `{row['term']}` | {row['kind']} | {row['documents']:,} |")
    lines.append("")

    (RESULTS / "glossary_candidates.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")

    print()
    print(f"  candidates              : {len(rows)}")
    print(f"  with a defining chunk   : {len(defined)}")
    print(f"  without one             : {len(undefined)}")
    print(f"wrote {RESULTS / 'glossary_candidates.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
