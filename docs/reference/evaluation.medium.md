---
id: evaluation
depth: medium
title: "How this was measured, and how much to trust it"
summary: "The question sets, the metrics, the intervals and the caveats."
audience: "someone using the tool seriously"
last_verified: 2026-11-16
depends_on: [evaluation]
---

## The question sets

- **Hand-written** - one question per pre-scale document, written by a person.
  Small, so its intervals are wide.
- **Synthetic** - {{eval.set_size.chunk_grounded}} questions, each written by a language model from one
  passage, with that passage treated as the only correct answer. Always
  labelled, and never pooled with the hand-written set.
- **Unanswerable** - questions verified absent from the corpus by searching
  for them, not by assuming.
- **Multi-factor** - questions naming a cancer type, a stage, a marker and a
  prior treatment together. A small set.

## The headline numbers

Finding the right document with the full pipeline:

- Hand-written: {{eval.recall_at_5.hybrid_rerank}}
- Synthetic: {{eval.recall_at_5.hybrid_rerank.chunk_grounded}}

The gap between those two is the point, not a detail. Keyword search alone
scores {{eval.recall_at_5.bm25}} on hand-written questions and
{{eval.recall_at_5.bm25.chunk_grounded}} on synthetic ones, because a question
written from a passage inherits that passage's vocabulary. The synthetic set
is easier, which is why it is labelled everywhere it appears.

## Worked example

One of the hand-written questions is *{{example.compare-methods.question}}*.
Here is where its expected passage ranked under each method:

{{example.compare-methods.movement}}

Scoring that question contributes one data point to each method's column in
the table above. A dash is a method that did not retrieve the passage at all,
which counts as a miss for that method's recall.

## What the intervals mean

Every number here carries how many questions it came from and a 95% interval.
On sets this size the intervals are wide enough that two methods can look
different while the measurement cannot tell them apart. When two intervals
overlap, that is the finding.

## What is not measured

Whether an answer is *good*. These metrics measure whether the right document
was retrieved. Nothing here measures clinical correctness, and no clinician
has reviewed any answer.

## Common confusions

- **"A high recall figure means the answers are right."** It means the
  expected document was among the top {{config.FINAL_TOP_K}} results for that
  fraction of questions. Whether the answer written from them is correct is a
  different question, and not one these metrics measure.
- **"The synthetic set is a bigger, better test."** It is bigger and easier.
  It is useful for comparing methods against each other on identical
  questions, not for absolute claims.
- **"A tighter interval means a better system."** It means more questions
  were asked.

## What was measured on which corpus

The corpus was cleaned and the index rebuilt in v1.2 ({{quality.words_removed}}, repairs checked against the raw downloads).
Only the question batteries and the retrieval regression were re-measured on the rebuilt index; every other figure on this
page (retrieval metrics, gate sweeps, latency, the safety review, the vector-backend crossover) was measured before the
rebuild, on {{quality.pre_chunks}}, and is not re-run. The live index has {{corpus.chunks}} chunks.

- **Re-run of a seen battery** (the v1.0 questions, unchanged): {{eval.battery.pass}}. Seen during development, so it shows only that
  the rebuild did not move it.
- **Held-out set** (written and committed before any run): {{eval.heldout.pass}}.
- **Synthetic chunk-grounded set**: {{eval.synthetic.chunk_hit}}.
- **Refusal, two layers**: on the held-out absent questions the gate alone stopped {{eval.heldout.refusal.gate_only}}, and end to end
  {{eval.heldout.refusal.end_to_end}}.
- **Regression across the rebuild**: {{quality.lost_questions}}.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
