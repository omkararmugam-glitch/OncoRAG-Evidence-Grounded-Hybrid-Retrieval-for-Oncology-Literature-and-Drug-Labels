---
id: how-to-read-an-answer
depth: large
title: "The answer object"
summary: "Every field of a generated answer and where it comes from."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [how-to-read-an-answer]
---

## `RAGAnswer` and the API's view of it

The pipeline returns a `RAGAnswer`; the API converts it in
`service/services/answer.py` and that conversion is the only code between the
model's output and the browser. It rewrites nothing: `answer_markdown` is
`answer.answer` verbatim, not stripped, not re-ordered, not split into
sections for the UI to reassemble.

| Field | Meaning | Source |
|---|---|---|
| `answer` | the generated text, verbatim | the model, plus closing lines appended by code |
| `sections_included` | tiers that earned a heading | `select_by_tier` |
| `tier_scores` | each surviving tier's best score | tier selection |
| `rejected_tiers` | tier to best score, for tiers dropped | tier selection |
| `citations` | verified / invalid / uncited | `src/citations.py`, post hoc |
| `disclaimers_added` | required lines the model omitted | `_ensure_disclaimers` |
| `refused_by` | `gate`, `llm` or `none` | derived from `error` plus a message test |
| `retrieved` | the reranked pool with every stage score | the retriever |
| `context` | the numbered blocks that reached the prompt | `build_context` |
| `decomposition` | how the question was routed | `src/decomposition.py` |
| `sub_retrievals` | per-factor pass, with its own gate outcome | the decomposed path |

## The parity guarantee

`tests/console/test_parity.py` runs a fixed set of questions through the real
pipeline inside a real HTTP request and asserts the API's answer text is
byte-identical, with sections, citations, refusal decision, disclaimers,
context-block numbering and the whole reranked pool equal. It generates once
per question and compares the HTTP view against that object, because
generation is non-deterministic and comparing two runs would test the model's
determinism rather than the API.

That test found a real defect: the API reported a required closing line on a
gate refusal that correctly does not carry one, because it applied the
disclaimer formula on a path the pipeline never reaches.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
