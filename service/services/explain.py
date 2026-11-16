"""Orchestration for /explain and /glossary. Logic lives in src/explain.py."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from src import explain as core
from src.config import CONFIG

from ..core.config import Settings
from ..schemas.explain import (
    DroppedPassage,
    DrugCoverageModel,
    DrugDocumentRow,
    ExplainPassage,
    ExplainResponse,
    ExplainVerifier,
    GlossaryList,
    GlossarySource,
    GlossaryTerm,
    QueryEvidence,
    SummarySupportRow,
    WithheldPassage,
)

CACHE = core.LRUCache(512)
_budget: core.SessionBudget | None = None

WITHHELD_NOTE = (
    "These passages were not shown because they describe something different "
    "from what this section is about. They are listed so nothing is hidden."
)
DROPPED_NOTE = (
    "These passages were retrieved for this topic but not shown, each for the reason given. "
    "The whole original text of each is listed so nothing is hidden."
)
SUMMARY_BUDGET_MESSAGE = (
    "The plain-language summary limit for this session has been reached. "
    "The passages above are unchanged."
)
SUMMARY_UNAVAILABLE_MESSAGE = (
    "A plain-language summary is not available right now. The passages above "
    "are unchanged."
)


def get_budget(settings: Settings) -> core.SessionBudget:
    global _budget
    if _budget is None or _budget.limit != settings.explain_summary_session_budget:
        _budget = core.SessionBudget(settings.explain_summary_session_budget)
    return _budget


def reset_state_for_tests() -> None:
    global _budget
    _budget = None
    CACHE._data.clear()


def doc_lookup_factory(corpus: Any):
    def lookup(document_id: str) -> dict[str, str | None]:
        doc = corpus.get_document(document_id)
        if doc is None:
            return {}
        return {
            "url": getattr(doc, "source_url", None),
            "license": getattr(doc, "license", None),
            "source_type": getattr(doc, "source_type", None),
        }

    return lookup


def to_response(
    outcome: core.ExplainOutcome,
    *,
    mode: str,
    index_version: str,
    request_id: str,
    summary_requested: bool,
    budget_exhausted: bool = False,
    summaries_remaining: int | None = None,
) -> ExplainResponse:
    passages = [
        ExplainPassage(
            number=p.number,
            label=p.label or (("M" if outcome.depth == "medium" else "L") + str(p.number)),
            chunk_id=p.chunk_id,
            document_id=p.document_id,
            title=p.title,
            section=p.section,
            text=p.text,
            tier=p.tier,
            url=p.url,
            license=p.license,
            reading_seconds=core.reading_time_seconds(p.text),
            source_type=p.source_type,
            source_label=p.source_label,
            why=p.why,
            title_incomplete=bool(p.title_issues),
            title_issues=p.title_issues,
            whole_section=p.whole_section,
            chunk_ids=p.chunk_ids,
        )
        for p in outcome.passages
    ]
    status = outcome.summary_status
    message = None
    if budget_exhausted:
        status, message = "budget_exhausted", SUMMARY_BUDGET_MESSAGE
    elif summary_requested and outcome.no_more_detail:
        status, message = "not_requested", None
    elif summary_requested and status == "failed":
        message = core.SUMMARY_UNVERIFIED
    elif summary_requested and status == "unavailable":
        message = SUMMARY_UNAVAILABLE_MESSAGE
    elif summary_requested and status == "not_requested":
        # Requested but no model call was made (retrieval-only mode).
        status, message = "unavailable", SUMMARY_UNAVAILABLE_MESSAGE

    return ExplainResponse(
        depth=outcome.depth,  # type: ignore[arg-type]
        passages=passages,
        summary=outcome.summary,
        summary_status=status,  # type: ignore[arg-type]
        summary_message=message,
        verifier=ExplainVerifier(
            outcome=outcome.verifier_outcome,  # type: ignore[arg-type]
            failed_checks=outcome.failed_checks,
        ),
        withheld_passages=[
            WithheldPassage(chunk_id=w.chunk_id, title=w.title, section=w.section, reason=w.reason)
            for w in outcome.withheld
        ],
        withheld_note=WITHHELD_NOTE if outcome.withheld else None,
        dropped_passages=[
            DroppedPassage(chunk_id=d.chunk_id, title=d.title, section=d.section, text=d.text,
                           reason_code=d.reason_code, reason=d.reason, source_label=d.source_label)
            for d in outcome.dropped
        ],
        dropped_note=DROPPED_NOTE if outcome.dropped else None,
        topic_query=outcome.query,
        query_evidence=QueryEvidence(
            titles=outcome.query_parts.titles, headings=outcome.query_parts.headings,
            factors=outcome.query_parts.factors, drugs=outcome.query_parts.drugs,
        ),
        drug_coverage=[
            DrugCoverageModel(
                drug=c.drug, total=c.total,
                documents=[DrugDocumentRow(document_id=d.document_id, title=d.title, source_label=d.source_label,
                                           shown=d.shown, in_answer=d.in_answer, dropped_reason=d.dropped_reason)
                           for d in c.documents],
            )
            for c in outcome.drug_coverage
        ],
        summary_support=[
            SummarySupportRow(sentence=c.sentence, supported=c.supported, passage=c.passage,
                              substring=c.substring, why=c.why)
            for c in outcome.support
        ],
        no_more_detail=outcome.no_more_detail,
        message=outcome.message,
        mode=mode,  # type: ignore[arg-type]
        index_version=index_version,
        reading_seconds=core.reading_time_seconds(" ".join(p.text for p in outcome.passages)),
        llm_calls=outcome.llm_calls,
        summaries_remaining=summaries_remaining,
        request_id=request_id,
        generated_at=datetime.now(UTC),
    )


# ---------------------------------------------------------------- glossary
GLOSSARY_PATH = Path(CONFIG.project_root) / "docs" / "reference" / "glossary_clinical.json"


@lru_cache(maxsize=1)
def _glossary_rows() -> list[dict]:
    if not GLOSSARY_PATH.exists():
        return []
    return json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))["terms"]


def clear_glossary_cache() -> None:
    _glossary_rows.cache_clear()


def _term_from(row: dict, corpus: Any) -> GlossaryTerm:
    source = None
    if row.get("chunk_id"):
        document_id = row["chunk_id"].split("::")[0]
        doc = corpus.get_document(document_id) if corpus is not None else None
        source = GlossarySource(
            chunk_id=row["chunk_id"],
            title=row.get("title") or "",
            tier=core.display_tier(row.get("tier") or ""),
            url=getattr(doc, "source_url", None) if doc else None,
            license=getattr(doc, "license", None) if doc else None,
        )
    return GlossaryTerm(
        id=row["id"],
        term=row["term"],
        kind=row["kind"],
        status=row["status"],
        definition=row.get("definition"),
        source=source,
        note=row.get("note") or None,
    )


def glossary_list(corpus: Any) -> GlossaryList:
    terms = [_term_from(r, corpus) for r in _glossary_rows()]
    terms.sort(key=lambda t: t.term.lower())
    defined = sum(1 for t in terms if t.status == "defined")
    return GlossaryList(terms=terms, defined=defined, no_definition_available=len(terms) - defined)


def glossary_term(name: str, corpus: Any) -> GlossaryTerm | None:
    wanted = re.sub(r"\s+", " ", name.strip().lower())
    for row in _glossary_rows():
        if row["id"] == wanted or row["term"].lower() == wanted:
            return _term_from(row, corpus)
    return None
