"""
Part 1(c): 40 passages, RAW beside CLEANED, for a human to check by eye.

The automated checks in scripts/fidelity_audit.py can only find what they were
told to look for. This script exists so a reader can find what they were not:
it prints the source text and the cleaned text side by side, with the source
URL, and makes no claim about either.

PASSAGES ARE CHOSEN FOR RISK, NOT AT RANDOM. A random sample of a 4,167
document corpus is mostly ordinary prose, where a cleaner has little to get
wrong. The selection is weighted towards the places where a transform can
change meaning: doses and units, percentages and hazard ratios, gene and
variant names, and tables. Each passage records why it was selected, so the
bias is visible rather than hidden, and a stratified random passage per tier
is included as a control.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CONFIG  # noqa: E402
from src.fidelity import (  # noqa: E402
    SHINGLE_WIDTH,
    TIER_SOURCES,
    cleaned_documents,
    codes,
    load_cleaned,
    quantities,
    raw_view,
    resolve_raw,
    shingles,
    source_of,
    words,
)

RESULTS = CONFIG.project_root / "evaluation" / "results"

_DOSE_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:mg|mcg|g|mL|Gy|cGy|IU)\b", re.IGNORECASE)
_STAT_RE = re.compile(r"\d+(?:\.\d+)?\s*%|[pP]\s*[<>=]\s*0?\.\d+|95% CI|hazard ratio|HR,")


def reason_for(text: str) -> str | None:
    """Why this passage is worth a human's attention, or None to skip it."""
    if _DOSE_RE.search(text):
        return "dose or unit"
    if _STAT_RE.search(text):
        return "statistic"
    if len(set(codes(text))) >= 2:
        return "gene, variant or trial identifiers"
    if len(quantities(text)) >= 3:
        return "several numbers"
    return None


def best_cleaned_match(raw_paragraph: str, cleaned: list[str]) -> str | None:
    """The cleaned paragraph sharing the longest verbatim run with the raw one."""
    raw_runs = shingles(words(raw_paragraph), min(SHINGLE_WIDTH, len(words(raw_paragraph))))
    if not raw_runs:
        return None
    best, best_overlap = None, 0
    for paragraph in cleaned:
        tokens = words(paragraph)
        overlap = len(raw_runs & shingles(tokens, min(SHINGLE_WIDTH, len(tokens))))
        if overlap > best_overlap:
            best, best_overlap = paragraph, overlap
    return best


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--total", type=int, default=40)
    parser.add_argument("--seed", type=int, default=20261110)
    args = parser.parse_args()

    tiers = sorted(TIER_SOURCES)
    per_tier = args.total // len(tiers)
    extra = args.total - per_tier * len(tiers)
    rng = random.Random(args.seed)

    blocks: list[str] = []
    index = 0
    for position, tier in enumerate(tiers):
        wanted = per_tier + (1 if position < extra else 0)
        paths = cleaned_documents([tier])
        rng.shuffle(paths)
        chosen = 0
        for path in paths:
            if chosen >= wanted:
                break
            doc = load_cleaned(path)
            raw = resolve_raw(doc)
            if raw is None:
                continue
            view = raw_view(raw)
            # One passage per document, so 40 passages are 40 documents.
            candidates = [
                (reason_for(paragraph), paragraph)
                for paragraph in view.kept_paragraphs
                if 25 <= len(paragraph.split()) <= 110
            ]
            interesting = [(why, text) for why, text in candidates if why]
            # The last passage of each tier is a random control, so the
            # risk-weighted selection can be compared against ordinary prose.
            if chosen == wanted - 1 and candidates:
                why, raw_paragraph = ("random control (not risk-selected)",
                                      rng.choice(candidates)[1])
            elif interesting:
                why, raw_paragraph = rng.choice(interesting)
            else:
                continue

            cleaned = best_cleaned_match(raw_paragraph, doc.paragraphs)
            if cleaned is None:
                continue

            index += 1
            chosen += 1
            blocks.append(f"### {index}. `{tier}` - {why}")
            blocks.append("")
            blocks.append(f"- Document: `{path.name}`")
            blocks.append(f"- Source: {doc.source_url}")
            blocks.append(f"- Fetcher: `{source_of(doc)}`")
            blocks.append("")
            blocks.append("**RAW (from the cached source):**")
            blocks.append("")
            blocks.append("> " + raw_paragraph.replace("\n", " ").strip())
            blocks.append("")
            blocks.append("**CLEANED (as indexed):**")
            blocks.append("")
            blocks.append("> " + cleaned.replace("\n", " ").strip())
            blocks.append("")

    header = [
        "# Fidelity audit sample: 40 passages, raw beside cleaned",
        "",
        "Generated by `scripts/fidelity_sample.py`. Nothing here is a claim "
        "that a passage is correct or incorrect - the point is that a reader "
        "can decide for themselves, which no automated check can do for them.",
        "",
        "**How these were chosen.** Weighted towards passages where a "
        "transform can change meaning: doses and units, percentages, hazard "
        "ratios and p-values, gene and variant identifiers. A random "
        "unweighted passage is included per tier as a control and is labelled "
        "as such. Each passage states why it was selected, so the bias in the "
        "sample is visible.",
        "",
        "**What to look for.** A number that changed or vanished; a drug, "
        "gene or stage name that changed or vanished; two words run together "
        "or one word split; a sentence whose subject was a cross-reference "
        "and now reads as a fragment; a qualifier such as `at least`, `up "
        "to`, `median`, `not` that is present in one column and not the "
        "other. Differences of whitespace, citation markers, figure labels "
        "and bracketed reference numbers are removals the cleaners document, "
        "and are expected.",
        "",
        "---",
        "",
    ]
    (RESULTS / "fidelity_audit_sample.md").write_text(
        "\n".join(header + blocks) + "\n", encoding="utf-8"
    )
    print(f"wrote {index} passages to {RESULTS / 'fidelity_audit_sample.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
