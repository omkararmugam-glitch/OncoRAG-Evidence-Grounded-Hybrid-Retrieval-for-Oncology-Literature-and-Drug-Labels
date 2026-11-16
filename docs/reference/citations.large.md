---
id: citations
depth: large
title: "Citation verification"
summary: "The checker, what it reports, and the cache interaction."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [citations]
---

## The mechanism

`build_context` numbers the surviving blocks. The grounding prompt requires a
bracketed number on each factual sentence. After generation,
`src/citations.py` parses the brackets and compares them with the blocks that
were supplied, returning a `CitationReport`:

| Field | Meaning |
|---|---|
| `cited` | numbers that matched a supplied block |
| `invalid_numbers` | numbers with no such block - a defect |
| `uncited_blocks` | blocks supplied and not referenced - not a fault |
| `has_any_citation` | whether the answer cited anything at all |
| `is_clean` | `invalid_numbers` is empty |

## Why post hoc rather than constrained generation

Constraining the model to emit only valid numbers would make an invalid
citation impossible and would also make it unmeasurable. The project needs the
measurement: an invalid citation means the model referred to something that
was not in front of it, which is the failure mode grounding exists to prevent.
Measured count across the {{eval.safety_review.n}} questions of the safety review: zero.

## Cache interaction

An answer with any invalid citation is never cached
(`service/services/answer.py::is_cacheable`). Caching a defective answer would
serve it again from memory after the defect was understood.

## Worked example

{{example.citations.hybrid_rerank}}

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
