"""
POST /explain, GET /glossary, GET /glossary/{term}.

/explain extends a section of an answer, or a term, to Medium or Large depth.
It never changes the original answer. Passages are verbatim chunks; the
optional summary is one extra model call, verified or not shown.

/glossary and /glossary/{term} never touch a model.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response

from src import explain as core
from src.config import CONFIG
from src.explain import EXPLAIN_PROMPT_VERSION

from ...core.config import Settings, get_settings
from ...core.errors import NotFoundError, error_responses
from ...core.logging import get_request_id
from ...core.metrics import llm_calls_total
from ...core.security import Principal, get_rate_limiter, require_viewer
from ...schemas.explain import ExplainRequest, ExplainResponse, GlossaryList, GlossaryTerm
from ...services import explain as svc
from ...services.pipeline import MANAGER
from ...state import get_corpus, get_executor

router = APIRouter(tags=["explain"])


def _session_id(request: Request, header: str | None) -> str:
    if header and 8 <= len(header) <= 80:
        return "s:" + header
    forwarded = request.headers.get("x-forwarded-for")
    client = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else "unknown")
    )
    return "ip:" + client


def build_cache_key(payload: ExplainRequest, state: object) -> str:
    """Section text + term + depth + summary flag + model + prompt version +
    index version, plus the question and exclusions, which change what is
    retrieved and shown."""
    term = (payload.term or "").strip()
    return core.explain_cache_key(
        section_text=(payload.section_text or "") if not term else "",
        term=term or (payload.section_id or ""),
        depth=payload.depth,
        summary=payload.summary,
        model=state.model_name,  # type: ignore[attr-defined]
        prompt_version=(
            f"{EXPLAIN_PROMPT_VERSION}:{state.prompt_hash}:"  # type: ignore[attr-defined]
            f"{(payload.question or '').strip()}:{','.join(sorted(payload.exclude_chunk_ids))}:"
            f"{','.join(sorted(payload.section_chunk_ids))}"
        ),
        index_version=state.index_version,  # type: ignore[attr-defined]
    )


@router.post(
    "/explain",
    response_model=ExplainResponse,
    responses=error_responses(401, 422, 429, 503, 500),
    summary="Extend a section or term to Medium or Large depth",
    description=(
        "Retrieves more passages for the section's topic through the existing "
        "retrieval pipeline and returns them VERBATIM with their source links "
        "and licences. The original answer is never replaced.\n\n"
        "`summary=true` adds ONE verified plain-language summary of only the "
        "returned passages (a second call only if the first fails "
        "verification). It is stricter-limited than /query and counted "
        "against a per-session budget; a cache hit costs nothing.\n\n"
        "When no model is available, or the budget is spent, the passages are "
        "still returned: `mode` is `retrieval_only` or `summary_status` says "
        "why there is no summary. When the documentation holds nothing more "
        "above the gate, `no_more_detail` is true and no prose is generated."
    ),
)
def post_explain(
    payload: ExplainRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    x_session_id: Annotated[str | None, Header()] = None,
) -> ExplainResponse:
    limiter = get_rate_limiter()
    if payload.summary:
        limiter.check(request, "explain_summary", settings.rate_limit_explain_summary_per_minute)
    else:
        limiter.check(request, "explain", settings.rate_limit_explain_per_minute)

    state = MANAGER.state
    request_id = get_request_id()
    section_text = payload.section_text or ""
    term = (payload.term or "").strip()
    key = build_cache_key(payload, state)
    budget = svc.get_budget(settings)
    session = _session_id(request, x_session_id)

    hit = svc.CACHE.get(key)
    if hit is not None:
        response.headers["X-Cache"] = "HIT"
        return hit.model_copy(
            update={
                "request_id": request_id,
                "cached": True,
                "summaries_remaining": budget.remaining(session),
            }
        )
    response.headers["X-Cache"] = "MISS"

    corpus = get_corpus()
    lookup = svc.doc_lookup_factory(corpus)
    # The query comes from the section's own evidence (the stored titles and headings of
    # the chunks it cited, plus the named factors), never from the user's wording.
    cited = []
    for chunk_id in payload.section_chunk_ids or payload.exclude_chunk_ids[:6]:
        chunk = corpus.get_chunk(chunk_id)
        if chunk is not None:
            cited.append({"title": chunk.title, "section": chunk.section, "document_id": chunk.document_id})
    parts = core.topic_query(question=payload.question or "", section_text=section_text, term=term, cited=cited)
    query = parts.query
    method = "hybrid_rerank" if CONFIG.use_reranker else "hybrid"
    flags = {"budget_exhausted": False}
    answer_texts = {}
    for chunk_id in payload.exclude_chunk_ids:
        chunk = corpus.get_chunk(chunk_id)
        if chunk is not None:
            answer_texts[chunk_id] = chunk.text
    answer_documents = {cid.split("::")[0] for cid in payload.exclude_chunk_ids}

    def document_cancer(document_id: str) -> str | None:
        record = corpus.get_document(document_id)
        return record.cancer_type if record else None

    section_cancers = {
        kind for kind in (document_cancer(c["document_id"]) for c in cited if c.get("document_id")) if kind and kind != "general"
    }

    def run() -> core.ExplainOutcome:
        retrieved = (
            state.retriever.retrieve(query, method=method, top_k=core.BUDGETS[payload.depth]["top_k"])
            if query.strip() else []
        )
        outcome = core.select_passages(
            retrieved,
            depth=payload.depth,
            question=payload.question or term,
            section_text=section_text or term,
            exclude_chunk_ids=set(payload.exclude_chunk_ids),
            lookup=lookup,
            answer_chunk_texts=answer_texts,
            section_chunks=corpus.section_chunks,
            query_parts=parts,
            section_cancers=section_cancers,
            document_cancers=corpus.document_cancers,
        )
        if payload.depth == "large" and parts.drugs:
            outcome.drug_coverage = core.drug_coverage(
                parts.drugs, documents_for_drug=corpus.documents_for_drug,
                outcome=outcome, answer_document_ids=answer_documents,
            )
        wants_summary = (
            payload.summary
            and outcome.passages
            and not outcome.no_more_detail
            and state.llm_available
        )
        if wants_summary:
            if not budget.try_spend(session):
                flags["budget_exhausted"] = True
                return outcome
            core.summarise(
                outcome,
                provider=state.pipeline.provider,
                topic=query,
                question=payload.question or term,
            )
            label = "failed" if outcome.summary_status == "unavailable" else "success"
            for _ in range(outcome.llm_calls):
                llm_calls_total.labels(outcome=label).inc()
        return outcome

    outcome = get_executor().run(run)
    result = svc.to_response(
        outcome,
        mode="full" if state.llm_available else "retrieval_only",
        index_version=state.index_version,
        request_id=request_id,
        summary_requested=payload.summary,
        budget_exhausted=flags["budget_exhausted"],
        summaries_remaining=budget.remaining(session),
    )
    # Cache what is a property of the inputs. A provider failure or an
    # exhausted budget is a property of the moment; caching it would keep
    # showing "unavailable" after the model came back.
    if result.summary_status not in ("unavailable", "budget_exhausted"):
        svc.CACHE.set(key, result)
    return result


@router.get(
    "/glossary",
    response_model=GlossaryList,
    responses=error_responses(401, 429, 500),
    summary="Clinical glossary: defined only by corpus chunks",
    description=(
        "Every term with its status. A term is `defined` only when a chunk of "
        "the corpus says what it is; the definition is that chunk's wording, "
        "verbatim, with the chunk cited. Other terms are "
        "`no_definition_available`. No language model is involved."
    ),
)
def get_glossary(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> GlossaryList:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    return svc.glossary_list(get_corpus())


@router.get(
    "/glossary/{term}",
    response_model=GlossaryTerm,
    responses=error_responses(401, 404, 429, 500),
    summary="One glossary term",
    description=(
        "A single term by name or id. A term that exists in the glossary but "
        "has no defining passage in the corpus returns **200** with "
        "`status: no_definition_available` and a null definition, so a client "
        "can say so; a name that is not in the glossary at all returns 404. "
        "No language model is involved."
    ),
)
def get_glossary_term(
    term: str,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> GlossaryTerm:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    found = svc.glossary_term(term, get_corpus())
    if found is None:
        raise NotFoundError("That term is not in the glossary.")
    return found
