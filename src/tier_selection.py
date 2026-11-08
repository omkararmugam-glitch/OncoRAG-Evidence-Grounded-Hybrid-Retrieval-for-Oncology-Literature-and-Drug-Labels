"""
Tier-aware chunk selection for sectioned answers.

WHY THIS EXISTS
---------------
The cross-encoder ranks every chunk on one global scale, so whichever tier is
strongest for a question takes all the top slots. Measured on this corpus for
"What is Type 2 diabetes and what medications treat it?":

    top 5  -> 5/5 patient_facing
    top 10 -> 7 patient_facing, 2 clinical_reference, 1 wikipedia_general

The drug-label content the question explicitly asks for does not appear until
rank 8. Filtering the top 5 by tier would therefore yield a single-section
answer for nearly every question, and the multi-tier feature would look like it
worked while doing nothing.

So selection is done PER TIER: the full reranked pool is grouped by
source_tier, each tier is gated on its own best chunk, and the best few chunks
are taken from every tier that passes. A tier that has nothing relevant
contributes nothing and gets no section - which is the point.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import CONFIG, Config, domain_of
from .logging_config import get_logger

logger = get_logger(__name__)

# Section heading for each tier, and the order sections appear in the answer.
# Within the medical domain: general background, then the patient view, then the
# technical detail. Then the legal domain, on the same principle - the rule
# first, then how courts have applied it.
TIER_SECTIONS: list[tuple[str, str, str]] = [
    (
        "wikipedia_general",
        "Overview (Wikipedia)",
        "General background and definitions.",
    ),
    (
        "patient_facing",
        "Patient Information (NCI Patient Version)",
        "What the cancer is, signs, diagnosis, stages and the treatment "
        "overview, in plain language.",
    ),
    (
        "clinical_reference",
        "Clinical Reference (PDQ Health Professional Version)",
        "Staging, histological and molecular subtypes, biomarkers, prognostic "
        "factors, treatment options by stage and subtype.",
    ),
    (
        "legal_reference",
        "Statutory and Contract Reference",
        "What the statute or contract clause says, quoted and cited.",
    ),
    (
        "legal_case_law",
        "Case Law (What Courts Have Held)",
        "How courts have decided the question: facts, issue, holding, "
        "reasoning, disposition.",
    ),
    # Added at the 4,000-document scale-up, and placed LAST in the medical
    # progression on purpose.
    #
    # The order of the medical sections is background -> patient -> clinical
    # reference, i.e. increasing specificity and increasing authority, and
    # these two continue that line in one direction while moving backwards in
    # another. A PDQ summary is settled guidance. A journal article is a single
    # study's findings, and a registry record is a study's intentions - neither
    # is guidance at all, and both are easy to read as though they were. Put
    # ahead of the PDQ section they would look like the headline answer; placed
    # after it they read as what they are: what the literature reports and what
    # is being investigated, after what the documentation establishes.
    #
    # The headings say so in their own words, which is the part a reader
    # actually sees. "What the Research Literature Reports" is a claim about
    # reports; "Registered Clinical Trials" is a claim about a registry.
    (
        "research_literature",
        "What the Research Literature Reports",
        "Findings reported by individual open-access studies: what was "
        "observed, in which population. Single studies, not guidance.",
    ),
    (
        "clinical_trials",
        "Registered Clinical Trials",
        "What trial records list: conditions studied, interventions, "
        "eligibility criteria, outcome measures and recruitment status. "
        "Records of studies, not findings and not guidance.",
    ),
]

TIER_ORDER = [tier for tier, _heading, _desc in TIER_SECTIONS]
TIER_HEADINGS = {tier: heading for tier, heading, _desc in TIER_SECTIONS}

# Suffix appended to a section heading when the answer spans BOTH domains.
#
# WHY THIS IS CONDITIONAL. A single-domain answer needs no domain label: every
# section is medical, and saying so on each heading is noise. A CROSS-DOMAIN
# answer needs it badly, because that is precisely the answer where a reader
# could otherwise take a statutory rule for a clinical one. So the label appears
# exactly when it carries information, and single-domain answers are emitted
# with the identical headings they had before the legal tiers existed.
DOMAIN_SUFFIXES = {
    "medical": " [Medical domain]",
    "legal": " [Legal domain]",
    "unknown": "",
}


def heading_for(tier: str, qualify_domain: bool = False) -> str:
    """Section heading for a tier, optionally marked with its domain."""
    heading = TIER_HEADINGS.get(tier, tier)
    if not qualify_domain:
        return heading
    return heading + DOMAIN_SUFFIXES.get(domain_of(tier), "")


def spans_domains(tiers: list[str]) -> bool:
    """True when these tiers come from more than one knowledge domain."""
    return len({domain_of(tier) for tier in tiers}) > 1


@dataclass
class TierSelection:
    """Which tiers earned a section, and the chunks backing them."""

    selected: list = field(default_factory=list)          # RetrievedChunk, best-first
    sections_included: list[str] = field(default_factory=list)
    tier_scores: dict[str, float] = field(default_factory=dict)   # best score per tier
    tier_counts: dict[str, int] = field(default_factory=dict)     # chunks kept per tier
    rejected_tiers: dict[str, float] = field(default_factory=dict)  # tier -> best score

    @property
    def is_empty(self) -> bool:
        return not self.selected


def select_by_tier(retrieved: list, config: Config = CONFIG) -> TierSelection:
    """Group reranked chunks by tier, gate each tier, take the best few from each.

    Args:
        retrieved: RetrievedChunk objects, best-first, ideally the FULL reranked
            pool rather than a truncated top-k - truncating first is exactly the
            problem this function exists to avoid.

    Returns:
        TierSelection with `selected` best-first overall and `sections_included`
        in the fixed display order (wikipedia -> patient -> clinical).
    """
    if not retrieved:
        return TierSelection()

    # USE_RELEVANCE_GATE=false must disable *all* score gating, not just the
    # global one. Without this the tier gate keeps filtering after the operator
    # has explicitly turned gating off, which is both surprising and a silent
    # way to lose every chunk.
    if not config.use_relevance_gate:
        threshold = float("-inf")
    elif config.use_relative_gate:
        # RELATIVE GATE. Cross-encoder logits have no stable absolute meaning:
        # a four-part question drags every candidate down together, so the same
        # relevance scores -3 on one query and -9 on another. What stays
        # informative is the gap to the best chunk in the SAME retrieval.
        #
        # The bar is therefore set per-retrieval, from the pool's own top score,
        # with a low absolute floor that only rejects obvious nonsense rather
        # than gatekeeping marginal-but-real matches.
        pool = [
            (i.rerank_score if i.rerank_score is not None else i.score)
            for i in retrieved
        ]
        top = max(pool)
        threshold = max(top - config.relative_margin, config.absolute_floor)
        logger.info(
            "Relative gate: pool top %.2f, margin %.1f, floor %.1f -> "
            "keep scores >= %.2f",
            top, config.relative_margin, config.absolute_floor, threshold,
        )
    else:
        threshold = config.tier_relevance_threshold

    grouped: dict[str, list] = {}
    for item in retrieved:
        grouped.setdefault(item.chunk.source_tier, []).append(item)

    selection = TierSelection()

    for tier, items in grouped.items():
        # Items inherit the reranked order, so the first is the tier's best.
        scores = [
            i.rerank_score for i in items if i.rerank_score is not None
        ] or [i.score for i in items]
        best = max(scores)
        selection.tier_scores[tier] = float(best)

        if best < threshold:
            # The tier's strongest chunk is still weak: no section for it.
            selection.rejected_tiers[tier] = float(best)
            logger.info(
                "TIER_GATE_REJECTED: %s best score %.3f < %.3f",
                tier, best, threshold,
            )
            continue

        # Within a passing tier, keep only chunks that individually clear the
        # bar. A tier can pass on one strong chunk while its others are noise.
        keep = [
            item for item in items
            if (item.rerank_score if item.rerank_score is not None else item.score)
            >= threshold
        ][: config.tier_top_k]

        if keep:
            selection.selected.extend(keep)
            selection.tier_counts[tier] = len(keep)

    if not selection.selected:
        return selection

    # Best-first overall, then cap the total so a three-tier answer cannot
    # triple the context budget.
    selection.selected.sort(
        key=lambda i: (i.rerank_score if i.rerank_score is not None else i.score),
        reverse=True,
    )
    if len(selection.selected) > config.max_context_blocks:
        selection.selected = selection.selected[: config.max_context_blocks]

    # Recompute from what SURVIVED the cap. A tier whose only chunks were cut
    # must not be announced as a section - that would produce an empty heading,
    # which is the exact failure mode this feature is supposed to avoid.
    surviving = {item.chunk.source_tier for item in selection.selected}
    selection.tier_counts = {
        tier: sum(1 for i in selection.selected if i.chunk.source_tier == tier)
        for tier in surviving
    }
    selection.sections_included = [t for t in TIER_ORDER if t in surviving]
    # Any tier known to the corpus but not in TIER_ORDER still gets a section,
    # appended last, so adding a fourth folder does not silently drop it.
    selection.sections_included += sorted(surviving - set(TIER_ORDER))

    logger.info(
        "Tier selection: sections=%s counts=%s rejected=%s",
        selection.sections_included, selection.tier_counts, selection.rejected_tiers,
    )
    return selection
