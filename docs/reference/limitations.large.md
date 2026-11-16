---
id: limitations
depth: large
title: "Limitations and known defects"
summary: "Everything unverified, missing, or measured to be wrong."
audience: "engineers"
last_verified: 2026-11-09
depends_on: [limitations]
---

## Not validated

No clinician has reviewed the corpus, the answers or the evaluation. There has
been no independent expert review of any kind. No measurement on these pages
substitutes for that.

## Measured failures

| What | Measured |
|---|---|
| Retrieval misses the expected document | {{eval.recall_at_5.hybrid_rerank}} of hand-written questions found it |
| Questions that regressed when the corpus grew | {{eval.regression.rate}} |
| Retrieval latency against its target | {{eval.latency.p95}} |
| Gate false-block rate | {{eval.gate.false_block_rate}} |
| Factor-value misfiles | present in multi-factor answers; counts in `factor_value_ab.json` |

## Evaluation limits

- One set is **synthetic** ({{eval.set_size.chunk_grounded}} model-written questions) and easier than real
  ones. Always labelled; never pooled.
- The **multi-factor set is small** and contains both
  regressions.
- The **unanswerable set has {{eval.set_size.unanswerable}} questions**, one short of its
  target, so rates measured on it have wide intervals.
- No independent expert review of the question sets.

## Corpus limits

- **Research articles filtered by licence.** CC BY, CC0 and public domain
  only; `nc`, `nd` and `sa` excluded. Relevant papers are absent for licence
  reasons alone.
- **Trial records are not clinical guidance.** They record what a study was
  registered to do.
- A **snapshot**, built {{index.built_at}}. No live update.
- About a tenth of chunks fall below `MIN_CHUNK_TOKENS`
  ({{config.MIN_CHUNK_TOKENS}}); the mechanism is identified and recorded in
  `evaluation/results/chunk_size_audit.json` rather than fixed.

## Operational limits

- The free-tier language-model quota cannot sustain real traffic. `/query`
  saturates at roughly two concurrent users on four CPU workers.
- Single region, single VM, no autoscaling.
- No SSO; two roles behind hashed bearer tokens.
- The parity and integration suites cannot run in CI, because they need the
  real index. They are a local release gate.

## Calibration that did not transfer

`POOL_FLOOR` is unchanged at {{config.POOL_FLOOR}} while the worst answerable
question's score moved to {{eval.gate.worst_answerable}}. The same constant
now implements a materially more permissive policy than the one it was chosen
to implement. Recorded in
`evaluation/results/relevance_gate_history.md`; the decision not to move it is
recorded there too, with the measurement that argued against moving it.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.

## Limits of the checks

- **No independent expert review.** The question sets, the glossary and the
  summaries were read by the people who built them, not by a clinician.
- **Numbers are checked for presence, not context.** The verifier confirms a
  figure appears in a cited passage. It does not confirm the passage is about
  the same drug, condition or population.
- **The relevance gate is nearly inert at this size.** The index holds
  {{release.vectors}} vectors. At {{eval.gate.measured_at}} the gate's floor
  separates answerable from unanswerable questions poorly: on a calibration
  set it stopped {{eval.gate_calibration.gate_only_absent}} absent questions
  and {{eval.gate_calibration.gate_only_answerable}}. Most refusals come from
  the writing step: {{eval.gate_calibration.end_to_end_absent}}.
- **Summaries are verified for numbers and names, not for meaning.** The
  checks confirm that each figure, drug, gene symbol and stage in a summary
  appears in the passages shown. A summary can still say something the
  passages do not mean.
- **Extractive expansions can show loosely related passages.** The passages are
  the closest the search returned, shown word for word. Passages that hold only
  source and licence lines, near-copies of text already shown, and passages about
  a different stage, biomarker or drug than the section names are left out and
  listed. When the gate does not filter the rest, some may still concern a nearby
  topic rather than the exact cancer type, stage or drug in the section.
- **Source and licence lines are still stored with the text.** The first chunk of
  most documents is mostly "Source:" and licence lines. Expansions hide them and list
  what they hid; the stored text and the index are unchanged until a rebuild of the
  data is approved, so the search can still return those chunks.
- **Older gate figures describe a much smaller, archived collection** and are
  not evidence about this index.
