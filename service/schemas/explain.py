"""Schemas for POST /explain and GET /glossary."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field, model_validator

from .common import ApiModel


class ExplainRequest(ApiModel):
    """Extend one answer section, or one glossary term, to Medium or Large."""

    model_config = ConfigDict(extra="forbid")

    section_id: str | None = Field(
        default=None, max_length=200,
        description="Heading of the answer section being extended. Requires section_text.",
    )
    section_text: str | None = Field(
        default=None, max_length=8000,
        description="The section's Small text exactly as shown. Used to build a topic query and the cache key; never altered.",
    )
    question: str | None = Field(default=None, max_length=2000, description="The question that produced the answer.")
    term: str | None = Field(default=None, max_length=120, description="A glossary term, instead of a section.")
    depth: Literal["medium", "large"]
    summary: bool = Field(default=False, description="Also return a verified plain-language summary of ONLY the shown passages.")
    exclude_chunk_ids: list[str] = Field(
        default_factory=list, max_length=60,
        description="Chunks the original answer already cited; not repeated.",
    )
    section_chunk_ids: list[str] = Field(
        default_factory=list, max_length=60,
        description=(
            "Chunks THIS section cited. The expansion query is built from their stored titles and "
            "headings plus the named factors; the user's own wording is never reused."
        ),
    )

    @model_validator(mode="after")
    def _one_subject(self) -> "ExplainRequest":
        has_term = bool(self.term and self.term.strip())
        has_section = bool(self.section_id and self.section_id.strip())
        if has_term == has_section:
            raise ValueError("send exactly one of section_id (with section_text) or term")
        if has_section and not (self.section_text and self.section_text.strip()):
            raise ValueError("section_id requires section_text")
        return self


class ExplainPassage(ApiModel):
    number: int
    label: str = Field(description="Namespaced citation label: M1, M2 for Medium, L1, L2 for Large. Never collides with the answer's [1], [2].")
    chunk_id: str
    document_id: str
    title: str
    section: str
    text: str = Field(description="The chunk body, exactly as indexed. Never edited.")
    tier: str = Field(description="Reader-facing source type, e.g. 'clinical reference'.")
    url: str | None = Field(default=None, description="Source link, or null when the document has none.")
    license: str | None = Field(default=None, description="Licence, or null when not recorded.")
    reading_seconds: int
    source_type: str | None = Field(default=None, description="From document metadata: fda_label, pdq, nci_non_pdq, ...")
    source_label: str = Field(default="", description="Reader-facing source type from metadata, e.g. 'FDA drug label'. Never 'PDQ' for DailyMed.")
    why: str = Field(default="", description="One line saying why this passage is shown, built from metadata, not generated.")
    title_incomplete: bool = Field(default=False, description="The stored title looks truncated or repeats its own name; it is shown as stored.")
    title_issues: list[str] = Field(default_factory=list)
    whole_section: bool = Field(default=False, description="True when the whole parent section (under 600 words) is shown, not only the matched chunk.")
    chunk_ids: list[str] = Field(default_factory=list, description="Every chunk the text is made of.")


class DroppedPassage(ApiModel):
    """A retrieved passage that was NOT shown, with the full original chunk and why."""

    chunk_id: str
    title: str
    section: str
    text: str = Field(description="The whole original chunk, unedited.")
    reason_code: str
    reason: str
    source_label: str = ""


class DrugDocumentRow(ApiModel):
    document_id: str
    title: str
    source_label: str
    shown: bool
    in_answer: bool
    dropped_reason: str | None = None


class DrugCoverageModel(ApiModel):
    drug: str
    total: int = Field(description="Every document in the corpus whose active moiety or title contains the drug.")
    documents: list[DrugDocumentRow]


class QueryEvidence(ApiModel):
    titles: list[str] = Field(default_factory=list)
    headings: list[str] = Field(default_factory=list)
    factors: list[str] = Field(default_factory=list)
    drugs: list[str] = Field(default_factory=list)


class SummarySupportRow(ApiModel):
    sentence: str
    supported: bool
    passage: str | None = None
    substring: str | None = None
    why: str = ""


class WithheldPassage(ApiModel):
    chunk_id: str
    title: str
    section: str
    reason: str = Field(description="Plain wording: what the passage is about instead.")


class ExplainVerifier(ApiModel):
    outcome: Literal["not_run", "passed", "regenerated", "failed", "unavailable"]
    failed_checks: list[str] = Field(default_factory=list)


class ExplainResponse(ApiModel):
    depth: Literal["medium", "large"]
    passages: list[ExplainPassage]
    summary: str | None = None
    summary_status: Literal["not_requested", "verified", "failed", "unavailable", "budget_exhausted"] = "not_requested"
    summary_message: str | None = Field(default=None, description="Shown when summary was requested and not returned.")
    verifier: ExplainVerifier
    withheld_passages: list[WithheldPassage] = Field(default_factory=list)
    withheld_note: str | None = None
    dropped_passages: list[DroppedPassage] = Field(default_factory=list)
    dropped_note: str | None = None
    topic_query: str = Field(default="", description="The query that was built from the section's evidence and handed to retrieval.")
    query_evidence: QueryEvidence = Field(default_factory=QueryEvidence)
    drug_coverage: list[DrugCoverageModel] = Field(default_factory=list, description="Large only: every document naming the section's drug, and what became of it.")
    summary_support: list[SummarySupportRow] = Field(default_factory=list)
    no_more_detail: bool = Field(default=False, description="True when nothing above the gate adds to the original; passages are then the closest ones, with no generated prose.")
    message: str | None = None
    mode: Literal["full", "retrieval_only"]
    index_version: str
    reading_seconds: int
    llm_calls: int = 0
    cached: bool = False
    summaries_remaining: int | None = None
    request_id: str
    generated_at: datetime


class GlossarySource(ApiModel):
    chunk_id: str
    title: str
    tier: str
    url: str | None = None
    license: str | None = None


class GlossaryTerm(ApiModel):
    id: str
    term: str
    kind: str
    status: Literal["defined", "no_definition_available"]
    definition: str | None = Field(default=None, description="Verbatim from the source chunk; null when none defines the term.")
    source: GlossarySource | None = None
    note: str | None = None


class GlossaryList(ApiModel):
    terms: list[GlossaryTerm]
    defined: int
    no_definition_available: int
