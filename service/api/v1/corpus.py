"""
GET /documents, /documents/{id}, /chunks/{id}, /corpus/stats, /corpus/facets.

Invariant 5 is the governing constraint. The corpus is 4,167 documents and
85,153 chunks, so:

  - every collection is server-paginated with a hard cap enforced by the
    schema (`page_size` max 100), not by convention;
  - filters and the title search are applied server-side, so a client never
    downloads rows in order to filter them;
  - even a single document's chunk list is paginated, because one FDA label
    can exceed 60 chunks and a PDQ professional summary over 100.

Document ids contain a slash (`clinical_reference/label_abemaciclib_...`),
which is why these routes use `:path` converters. Without that, FastAPI
matches only the tier segment and every lookup 404s - a failure that looks
like missing data rather than a routing bug.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request

from ...core.config import Settings, get_settings
from ...core.errors import NotFoundError, error_responses
from ...core.logging import get_request_id
from ...core.security import Principal, get_rate_limiter, require_viewer
from ...schemas.common import Page, PageMeta
from ...schemas.corpus import (
    MAX_PAGE_SIZE,
    ChunkDetail,
    CorpusStatsResponse,
    DocumentDetail,
    DocumentSummary,
    IndexInfo,
)
from ...services.pipeline import MANAGER
from ...state import get_corpus

router = APIRouter(tags=["corpus"])


def _summary(record: Any) -> DocumentSummary:
    return DocumentSummary(
        document_id=record.document_id,
        title=record.title,
        source_tier=record.source_tier,
        cancer_type=record.cancer_type,
        source=record.source,
        license=record.license,
        source_url=record.source_url,
        word_count=record.words or record.token_total,
        chunk_count=record.chunk_count,
        fetched_at=record.fetched_at,
    )


@router.get(
    "/documents",
    response_model=Page[DocumentSummary],
    responses=error_responses(401, 422, 429),
    summary="Browse the corpus",
    description=(
        "Server-paginated and server-filtered. `page_size` is capped at "
        f"{MAX_PAGE_SIZE}; the browser never receives a full-corpus payload."
    ),
)
def list_documents(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    tier: str | None = Query(default=None),
    cancer_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    license: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=MAX_PAGE_SIZE),
    sort: str = Query(default="title", pattern="^(title|chunks|words|tier)$"),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> Page[DocumentSummary]:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    corpus = get_corpus()
    rows, total = corpus.list_documents(
        tier=tier,
        cancer_type=cancer_type,
        source=source,
        license_filter=license,
        search=search,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
    )
    return Page[DocumentSummary](
        items=[_summary(row) for row in rows],
        meta=PageMeta.build(page, page_size, total),
        request_id=get_request_id(),
        index_version=MANAGER.state.index_version,
    )


@router.get(
    "/documents/{document_id:path}/chunks",
    response_model=Page[ChunkDetail],
    responses=error_responses(401, 404, 422, 429),
    summary="A page of one document's chunks",
    description=(
        "Server-side paginated, because a document in this corpus can hold "
        "several hundred chunks and the browser is never sent a whole "
        "document's worth. Each chunk carries the `indexed_text` actually "
        "embedded, which differs from `text` by the contextual title and "
        "section prefix."
    ),
)
def list_document_chunks(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    document_id: str = Path(...),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=MAX_PAGE_SIZE),
) -> Page[ChunkDetail]:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    corpus = get_corpus()
    record = corpus.get_document(document_id)
    if record is None:
        raise NotFoundError(f"No document {document_id!r} in the loaded index.")
    chunks, total = corpus.document_chunks(document_id, page=page, page_size=page_size)
    items = [
        ChunkDetail(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            document_title=chunk.title,
            section=chunk.section,
            section_role=getattr(chunk, "section_role", "generic"),
            source_tier=chunk.source_tier,
            source_url=getattr(chunk, "source_url", "") or None,
            token_count=chunk.token_count,
            text=chunk.text,
            indexed_text=getattr(chunk, "indexed_text", None) or None,
            position_in_document=corpus.chunk_position(chunk.chunk_id),
        )
        for chunk in chunks
    ]
    return Page[ChunkDetail](
        items=items,
        meta=PageMeta.build(page, page_size, total),
        request_id=get_request_id(),
        index_version=MANAGER.state.index_version,
    )


@router.get(
    "/documents/{document_id:path}",
    response_model=DocumentDetail,
    responses=error_responses(401, 404, 429),
    summary="One document's metadata",
    description=(
        "Metadata and provenance for a single document: its tier, source "
        "URL, licence, cancer-type label, word and chunk counts. The chunks "
        "themselves are a separate paginated endpoint."
    ),
)
def get_document(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    document_id: str = Path(...),
) -> DocumentDetail:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    record = get_corpus().get_document(document_id)
    if record is None:
        raise NotFoundError(f"No document {document_id!r} in the loaded index.")
    return DocumentDetail(
        **_summary(record).model_dump(),
        sections=record.sections,
        content_hash=record.content_hash,
        path=record.path,
    )


@router.get(
    "/chunks/{chunk_id:path}",
    response_model=ChunkDetail,
    responses=error_responses(401, 404, 429),
    summary="One chunk, as indexed",
    description=(
        "Returns the chunk body and, separately, the contextually-prefixed "
        "`indexed_text` that was actually embedded and BM25-tokenized. The "
        "two differ, and the difference explains retrievals the bare body "
        "does not."
    ),
)
def get_chunk(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
    chunk_id: str = Path(...),
) -> ChunkDetail:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    corpus = get_corpus()
    chunk = corpus.get_chunk(chunk_id)
    if chunk is None:
        raise NotFoundError(f"No chunk {chunk_id!r} in the loaded index.")
    return ChunkDetail(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        document_title=chunk.title,
        section=chunk.section,
        section_role=getattr(chunk, "section_role", "generic"),
        source_tier=chunk.source_tier,
        source_url=getattr(chunk, "source_url", "") or None,
        token_count=chunk.token_count,
        text=chunk.text,
        indexed_text=getattr(chunk, "indexed_text", None) or None,
        position_in_document=corpus.chunk_position(chunk_id),
    )


@router.get(
    "/corpus/stats",
    response_model=CorpusStatsResponse,
    responses=error_responses(401, 429),
    summary="Corpus composition and index info",
    description=(
        "Document and chunk counts by tier, cancer type, source and "
        "licence, plus the index version and the embedding model. These are "
        "aggregates computed from the loaded index, not a corpus dump."
    ),
)
def corpus_stats(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> CorpusStatsResponse:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    corpus = get_corpus()
    state = MANAGER.state
    stats = corpus.statistics()
    info = corpus.index_info()
    return CorpusStatsResponse(
        **stats,
        index=IndexInfo(index_version=state.index_version, **info),
        request_id=get_request_id(),
        index_version=state.index_version,
    )


@router.get(
    "/corpus/facets",
    responses=error_responses(401, 429),
    summary="Distinct filter values for the corpus table",
    description=(
        "Small lists of tier, cancer-type, source and licence values. Exists "
        "so the UI can populate filter dropdowns without downloading the "
        "corpus to derive them."
    ),
)
def corpus_facets(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_viewer)],
) -> dict[str, Any]:
    get_rate_limiter().check(request, "read", settings.rate_limit_read_per_minute)
    return {
        **get_corpus().facets(),
        "request_id": get_request_id(),
        "index_version": MANAGER.state.index_version,
    }
