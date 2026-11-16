---
id: explain-more
depth: large
title: "Small, Medium and Large"
summary: "Mechanics, API, caching, limits and failure behaviour of the depth control."
audience: "engineers"
last_verified: 2026-11-16
depends_on: [how-to-read-an-answer]
---

## Request and response

`POST /api/v1/explain` takes either a section (`section_id` with its
`section_text` and the `question`) or a `term`, a `depth` of `medium` or
`large`, and a `summary` flag. The response carries `passages` (chunk id,
text, source type, link, licence), `summary` (nullable), `verifier` (outcome and
failed checks), `withheld_passages`, `mode` (`full` or `retrieval_only`),
`no_more_detail` and `index_version`. The index version for this release is
{{release.index_version}}.

`GET /api/v1/glossary` and `GET /api/v1/glossary/{term}` never call a model.

## Retrieval

The topic query is built without a model: the question plus the first two
sentences of the section with citation markers removed (or, for a term, a
plain "what is" question). It goes to `retriever.retrieve` through the same
method the main pipeline uses. Retrieval, fusion, reranking, chunking, gate
thresholds and prompts are unchanged. Medium and Large differ only in how many
candidates are requested and how many passages are shown.

After retrieval: the existing pool floor `POOL_FLOOR` ({{config.POOL_FLOOR}})
decides whether anything counts as relevant; chunks the answer already cited
are removed; a stable sort moves the level's preferred source types first;
passages naming a different value of a named factor are withheld; the budget
caps passages and characters.

## The gate at this index size

The floor was measured on an index of {{eval.gate.measured_at}}. At that size
it barely separates answerable from unanswerable questions, so the "does not
contain more detail" outcome is driven mostly by exclusion and scope, not by
the gate. This is stated in the Limitations page and is not hidden here.

## Summary verification

One draft; on a blocking finding, one regeneration with the specific tokens
fed back; then, if it still fails, no summary. The checks are the main
verifier's: numeric, entity, quote, support, scope, leakage and denial. A
summary containing a source folder name fails. A model reply that is only the
refusal sentence is treated as no summary.

## Caching, limits, failure

The cache key hashes the section text, term, depth, summary flag, model,
prompt version and index version, and also the question and the exclusion set,
because those change what is retrieved. A provider failure or an exhausted
budget is not cached. Summary requests have a stricter per-IP rate limit than
plain expansion and a per-session budget; a cache hit costs nothing. A 429 or
any provider error returns the passages with `summary_status` explaining.

## What this does not establish

Passages are verbatim, so numbers in them are preserved by construction. A
summary's numbers are checked for presence in the passages, not for context.
There has been no independent expert review of the glossary or the summaries.

> **What this is not**
>
> Not medical advice. Not a tool for diagnosis or treatment planning. Not a
> substitute for an oncologist, who has your full clinical picture and this
> system does not.
