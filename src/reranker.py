"""
Cross-encoder reranking.

The bi-encoder in embeddings.py encodes the query and the chunk *independently*
and compares the two vectors. That is what makes it fast enough to search
thousands of chunks - the chunk vectors are precomputed - but it also means the
model never sees the query and the chunk together, so it cannot reason about how
they relate.

A cross-encoder does the opposite trade. It concatenates (query, chunk) into a
single input and runs a full transformer forward pass over the pair, producing
one relevance score. Far more accurate, and far slower: nothing can be
precomputed, and cost is linear in the number of candidates. Scoring the whole
corpus this way is out of the question.

Hence the standard two-stage design used here: cheap retrieval casts a wide net
(vector + BM25 + RRF), then the cross-encoder re-scores only the top
`rerank_candidates` of that net. The cap - 15-20 - is the knob that keeps
interactive latency reasonable.
"""

from __future__ import annotations

from pathlib import Path

import re

from .config import CONFIG, Config
from .embeddings import ModelLoadError
from .logging_config import get_logger

logger = get_logger(__name__)

# Sections that ARE the direct answer to "what drug treats X" / "how is it
# dosed". Matched on the start of the heading path, so
# "Dosage and Administration > Renal impairment" counts too.
ANSWER_SECTIONS = ("indications", "dosage")

# Treatment-seeking intent. Deliberately requires an explicit request for a
# drug or treatment - not merely the presence of a drug name - so that a
# question ABOUT a drug's risks does not get its Indications section promoted
# over the risk content it actually asked for.
_TREATMENT_INTENT = re.compile(
    r"\b("
    r"what (?:medication|medicine|drug|treatment)s?\b"
    r"|which (?:medication|medicine|drug|treatment)s?\b"
    r"|what (?:is|are) (?:used|prescribed|given|indicated)\b"
    # Allow up to three words between the noun and the verb, so phrasings
    # like "which medicine must be taken before a meal" are caught.
    r"|(?:medication|medicine|drug)s?\b(?:\s+\w+){0,3}\s+"
    r"(?:used|prescribed|given|indicated|taken|offered|recommended)\b"
    r"|first[- ]line\b|first (?:medication|medicine|drug|treatment)\b"
    r"|used to (?:treat|manage)\b|treated with\b|indicated for\b"
    r"|how (?:is|are) .{0,40}(?:treated|managed)\b"
    r"|what (?:treats|helps with)\b"
    r")",
    re.IGNORECASE,
)

# Words too common to prove topical overlap on their own.
_GENERIC = {
    "what", "which", "how", "why", "is", "are", "the", "and", "for", "with",
    "used", "use", "treat", "treated", "treatment", "manage", "managed",
    "medication", "medicine", "drug", "drugs", "typically", "commonly",
    "usually", "risk", "risks", "increase", "connected", "problems", "patient",
    "patients", "it", "its", "of", "to", "in", "on", "a", "an",
}


def wants_treatment_info(query: str) -> bool:
    """True when the question explicitly asks which drug/treatment is used."""
    return bool(_TREATMENT_INTENT.search(query))


def _shares_content_word(query: str, text: str) -> bool:
    """Guard: the chunk must share a non-generic word with the question.

    Stops the boost promoting an Indications section from a completely
    unrelated drug simply because the question asked for "a medication".
    """
    from .bm25_index import tokenize

    query_terms = {t for t in tokenize(query) if t not in _GENERIC and len(t) > 3}
    if not query_terms:
        return True
    return bool(query_terms & set(tokenize(text)))


def reordered(base_scores: list[float], tuned_scores: list[float]) -> list[float]:
    """The base scores, handed out in the fine-tuned model's order.

    Only the order changes: the set of scores, and so the top score the relevance gate reads, stays the base
    model's. No threshold calibrated on the base model has to move.
    """
    out = [0.0] * len(base_scores)
    order = sorted(range(len(base_scores)), key=lambda i: -tuned_scores[i])
    for score, position in zip(sorted(base_scores, reverse=True), order):
        out[position] = score
    return out


class CrossEncoderReranker:
    """Re-scores retrieved chunks with a cross-encoder, best-first."""

    def __init__(self, config: Config = CONFIG) -> None:
        self.config = config
        self.model_name = config.cross_encoder_model
        self._model = None
        self._tuned = None

    @property
    def tuned_model(self):
        """The fine-tuned cross-encoder (RERANKER=finetuned). Missing weights are an error, never the base model."""
        if self._tuned is None:
            from sentence_transformers import CrossEncoder

            directory = Path(self.config.reranker_finetuned_dir)
            if not (directory / "config.json").exists():
                raise ModelLoadError(f"RERANKER=finetuned but {directory} holds no model. "
                                     "Build it with scripts/finetune_reranker.py, or set RERANKER=base.")
            self._tuned = CrossEncoder(str(directory))
        return self._tuned

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder

            logger.info("Loading cross-encoder: %s", self.model_name)
            print(f"[reranker] loading cross-encoder: {self.model_name} ...")
            try:
                self._model = CrossEncoder(self.model_name)
            except Exception as exc:
                raise ModelLoadError(
                    f"Could not load the cross-encoder {self.model_name!r}.\n"
                    f"  Cause: {type(exc).__name__}: {exc}\n"
                    "  The model is downloaded from Hugging Face on first use.\n"
                    "  To run without it, set USE_RERANKER=false in .env - "
                    "retrieval still works, just without the rerank stage."
                ) from exc
            logger.info("Cross-encoder loaded.")
            print("[reranker] loaded.")
        return self._model

    def rerank(self, query: str, candidates: list, top_k: int | None = None) -> list:
        """Re-order RetrievedChunk candidates by cross-encoder relevance.

        Args:
            query: the user question.
            candidates: RetrievedChunk objects from hybrid retrieval. Should
                already be capped at config.rerank_candidates by the caller.
            top_k: how many to keep. Defaults to config.final_top_k.

        Returns:
            The top_k candidates, re-sorted, with `rerank_score` filled in and
            `method` set to "hybrid+rerank". The RRF and per-retriever scores
            are preserved so the demo can show how the ordering changed.
        """
        top_k = top_k or self.config.final_top_k
        if not candidates:
            return []

        # Hard safety cap. Even if a caller forgets, the cross-encoder never
        # sees an unbounded candidate list.
        capped = candidates[: self.config.rerank_candidates]

        # The cross-encoder is a RETRIEVAL scorer, not the LLM, so it sees the
        # contextually-prefixed text like the other two retrievers. Feeding it
        # the bare body would strip the document identity the prefix exists to
        # provide, and the reranker is the stage that decides what survives.
        pairs = [
            (query, candidate.chunk.for_indexing() if self.config.rerank_on_indexed_text
             else candidate.chunk.text)
            for candidate in capped
        ]
        scores = self.model.predict(pairs)
        if self.config.reranker == "finetuned":
            scores = reordered([float(s) for s in scores], [float(s) for s in self.tuned_model.predict(pairs)])
        elif self.config.reranker != "base":
            raise ValueError(f"RERANKER must be 'base' or 'finetuned', not {self.config.reranker!r}")

        # A multi-intent question dilutes the cross-encoder's score for the
        # chunk that answers ONE intent precisely (see Config.section_boost for
        # the diagnosed case). This rule is explicit, deterministic and logged -
        # never a silent nudge to the ranking.
        boost_applies = (
            self.config.use_section_boost
            and self.config.section_boost
            and wants_treatment_info(query)
        )
        if boost_applies:
            logger.info(
                "SECTION_BOOST armed: query asks for a treatment; "
                "Indications/Dosage sections get %+.2f",
                self.config.section_boost,
            )

        for candidate, score in zip(capped, scores):
            base = float(score)
            boost = 0.0

            if boost_applies:
                section = (candidate.chunk.section or "").strip().lower()
                if section.startswith(ANSWER_SECTIONS) and _shares_content_word(
                    query, candidate.chunk.for_indexing()
                ):
                    boost = self.config.section_boost
                    logger.info(
                        "SECTION_BOOST applied %+.2f: %s [%s] %.2f -> %.2f",
                        boost, candidate.chunk.chunk_id, candidate.chunk.section,
                        base, base + boost,
                    )

            candidate.rerank_base_score = base
            candidate.rerank_boost = boost
            candidate.rerank_score = base + boost
            candidate.score = candidate.rerank_score   # final ranking stage wins
            candidate.method = "hybrid+rerank"

        # Cross-encoder scores are raw logits, not probabilities: they are
        # commonly negative, and only their ORDER is meaningful. Do not present
        # them to users as a confidence percentage.
        capped.sort(key=lambda c: c.rerank_score, reverse=True)
        return capped[:top_k]


# Process-wide singleton, mirroring get_embedding_model(). An experiment sweep
# builds a new HybridRetriever per configuration; without this, each one would
# load the cross-encoder from scratch and the model-loading time would dominate
# the sweep.
_SHARED_RERANKER: CrossEncoderReranker | None = None


def get_reranker(config: Config = CONFIG) -> CrossEncoderReranker:
    global _SHARED_RERANKER
    if (
        _SHARED_RERANKER is None
        or _SHARED_RERANKER.model_name != config.cross_encoder_model
    ):
        _SHARED_RERANKER = CrossEncoderReranker(config)
    else:
        # Same model, possibly different rerank_candidates / final_top_k.
        _SHARED_RERANKER.config = config
    return _SHARED_RERANKER
