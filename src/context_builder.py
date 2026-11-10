"""
Context assembly for the LLM prompt.

Three jobs:

1. DEDUPLICATE. Overlapping chunk windows and repeated boilerplate mean two
   retrieved chunks are sometimes near-identical. Feeding both wastes context
   budget and biases the model toward whatever the duplicate says. Similarity is
   measured with token-set Jaccard, which is cheap and good enough at the
   near-duplicate threshold we care about.

2. LABEL. Every chunk enters the prompt inside a numbered block carrying its
   document title, section and source tier. The model is told to cite those
   numbers, which is what makes citations traceable rather than invented - the
   citation resolver in citations.py can map [1] back to a real chunk.

3. BUDGET. Blocks are added until max_context_chars is reached, so a large
   final_top_k cannot silently blow past the model's context window.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .bm25_index import tokenize
from pathlib import Path

from .config import CONFIG, TIER_LABELS, Config


@dataclass
class ContextBlock:
    """One numbered source block as it appears in the prompt."""

    number: int              # 1-based; this is the [n] the model cites
    chunk_id: str
    document_id: str
    title: str
    section: str
    source_tier: str
    doc_path: str
    text: str
    score: float
    source_url: str = ""
    # Which sub-question(s) retrieved this block, when the question was
    # decomposed. Empty on the single-pass path, which is what keeps that
    # path's prompt byte-identical to what it was before decomposition existed.
    sub_questions: list[str] = field(default_factory=list)


@dataclass
class BuiltContext:
    """The assembled prompt context plus the blocks it was built from."""

    text: str
    blocks: list[ContextBlock]
    dropped_duplicates: int = 0
    truncated: bool = False

    @property
    def is_empty(self) -> bool:
        return not self.blocks


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    intersection = len(a & b)
    union = len(a | b)
    return intersection / union if union else 0.0


def deduplicate(retrieved: list, threshold: float) -> tuple[list, int]:
    """Drop chunks that are near-identical to a higher-ranked one.

    Input order is assumed to be best-first, so the survivor of any duplicate
    pair is always the better-ranked chunk.
    """
    kept: list = []
    kept_token_sets: list[set[str]] = []
    dropped = 0

    for candidate in retrieved:
        tokens = set(tokenize(candidate.chunk.for_indexing()))
        if any(_jaccard(tokens, existing) >= threshold for existing in kept_token_sets):
            dropped += 1
            continue
        kept.append(candidate)
        kept_token_sets.append(tokens)

    return kept, dropped


def reorder_for_position_bias(items: list) -> list:
    """Reorder best-first results so the strongest land at both ENDS.

    Counters the "Lost in the Middle" effect (Liu et al., 2023, *Lost in the
    Middle: How Language Models Use Long Contexts*): LLM accuracy on a fact is
    highest when it sits near the START or the END of the context and measurably
    lowest when it is buried in the middle. The curve is U-shaped, and it holds
    even for models whose advertised context window is far larger than the input.

    A plain score-sorted context therefore does the worst possible thing with a
    strong second-place chunk: it puts it at position 2, deep inside the block
    the model attends to least.

    So the ranking is dealt alternately to the front and the back:

        rank 1 -> first          rank 2 -> last
        rank 3 -> second         rank 4 -> second-to-last
        rank 5 -> third          ...

    For five reranked chunks the emitted order is [1, 3, 5, 4, 2] - highest
    relevance at both edges, weakest material in the middle where degradation
    costs least.

    Note this changes only the ORDER of blocks in the prompt. The citation
    numbers are assigned after this reordering, so [1] is still whatever the
    model sees first; retrieval, scores and the set of chunks are untouched.
    """
    if len(items) <= 2:
        return list(items)

    front: list = []
    back: list = []
    for position, item in enumerate(items):
        (front if position % 2 == 0 else back).append(item)
    return front + list(reversed(back))


def _block_text(index: int, item, chunk_sources: dict[str, list[str]] | None) -> str:
    chunk = item.chunk
    tier_label = TIER_LABELS.get(chunk.source_tier, chunk.source_tier)
    # The URL line appears only for tiers that carry upstream provenance; an
    # empty "URL:" field would invite the model to invent one.
    url_line = f"    URL: {chunk.source_url}\n" if chunk.source_url else ""
    # Only emitted when the question was decomposed, so the single-pass prompt
    # is unchanged.
    labels = (chunk_sources or {}).get(chunk.chunk_id, [])
    answers_line = f"    ANSWERS: {', '.join(labels)}\n" if labels else ""
    return (
        f"[{index}] SOURCE: {chunk.title}\n"
        f"    SECTION: {chunk.section}\n"
        # THE DISPLAY LABEL ONLY. The raw folder key used to be appended
        # here, and every prompt's Sources section asks the model to print the
        # source tier - so 3 of 3 measured answers printed
        # "(clinical_reference)" to the reader. The key is an implementation
        # detail: the API and dashboard read `ContextBlock.source_tier` from
        # the object, never from this text.
        f"    TIER: {tier_label}\n"
        # THE FILENAME, NOT THE PATH. The full path carries the corpus
        # folder - `data/documents/clinical_reference/...` - and the model read
        # the folder out of it and grouped its Sources list by it in 97.4% of
        # 78 generated answers, AFTER the raw key had been removed from the
        # TIER line above. One leak, two sources; fixing one changed nothing.
        #
        # Which document a chunk came from is provenance the model may use.
        # Which folder it sits in is an implementation detail.
        f"    FILE: {Path(chunk.doc_path).name}\n"
        f"{url_line}"
        f"{answers_line}"
        f"    CONTENT:\n{chunk.text.strip()}\n"
    )


def build_context(
    retrieved: list,
    config: Config = CONFIG,
    chunk_sources: dict[str, list[str]] | None = None,
) -> BuiltContext:
    """Turn retrieved chunks into a labelled, deduplicated context string.

    `chunk_sources` maps chunk_id -> the sub-question labels that retrieved it,
    and is supplied only on the decomposition path. When it is None - which is
    every single-intent question - the rendered block text is byte-identical to
    what it was before decomposition existed.

    ORDER OF OPERATIONS: dedupe -> BUDGET -> reorder -> number.

    The budget is applied to the best-first list, BEFORE position reordering.
    It used to run after, which meant truncation cut from the END of the
    reordered list - and the reordering puts the rank-2 chunk at the end. So
    whenever the context overflowed, the second-best chunk was the first thing
    dropped (the step-21 finding behind q65). In a factor-sectioned answer the
    merge interleaves factors, so rank 2 is the SECOND FACTOR's best chunk:
    measured on "relapsed or refractory AML with a FLT3 mutation", all three
    "Treatment of Refractory or Recurrent AML" chunks were cut while the weakest
    chunk in the pool survived, and the relapsed factor vanished from the
    answer. Budgeting first means truncation always drops the weakest material.
    """
    if not retrieved:
        return BuiltContext(text="", blocks=[], dropped_duplicates=0)

    unique, dropped = deduplicate(retrieved, config.dedupe_threshold)

    ordering = (config.context_ordering or "reranked").strip().lower()
    if ordering not in ("reranked", "score_sorted"):
        raise ValueError(
            f"CONTEXT_ORDERING must be 'reranked' or 'score_sorted', got {ordering!r}"
        )

    # BUDGET, best-first. Always admit the first block, even if it alone
    # exceeds the budget - an empty context would be worse than a slightly
    # over-budget one.
    fitted: list = []
    total_chars = 0
    truncated = False
    for item in unique:
        size = len(_block_text(len(fitted) + 1, item, chunk_sources))
        if fitted and total_chars + size > config.max_context_chars:
            truncated = True
            break
        fitted.append(item)
        total_chars += size

    # Position reordering now only rearranges what already fits.
    if ordering == "reranked":
        fitted = reorder_for_position_bias(fitted)

    blocks: list[ContextBlock] = []
    rendered: list[str] = []
    for index, item in enumerate(fitted, start=1):
        chunk = item.chunk
        rendered.append(_block_text(index, item, chunk_sources))
        blocks.append(
            ContextBlock(
                number=index,
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                title=chunk.title,
                section=chunk.section,
                source_tier=chunk.source_tier,
                doc_path=chunk.doc_path,
                source_url=chunk.source_url,
                text=chunk.text.strip(),
                score=float(item.score),
                sub_questions=list((chunk_sources or {}).get(chunk.chunk_id, [])),
            )
        )

    return BuiltContext(
        text="\n".join(rendered).strip(),
        blocks=blocks,
        dropped_duplicates=dropped,
        truncated=truncated,
    )
