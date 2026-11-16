---
id: limitations
depth: medium
title: "Limitations, stated plainly"
summary: "What is unverified, missing, or known to be wrong."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [limitations]
---

## No clinical validation

No oncologist, and no clinician of any kind, has reviewed the answers this
system produces. There has been no independent expert review of the corpus,
the answers or the evaluation. This is the limitation that matters most and no
measurement on these pages substitutes for it.

## Evaluation limits

- One evaluation set is **synthetic**: {{eval.set_size.chunk_grounded}} questions written by a language
  model from single passages. Easier than real questions, always labelled,
  never pooled with the hand-written set.
- The generating model rated its own confidence at the top of the scale for
  every question, so that signal was useless for sampling, and the human audit
  sample had to be chosen on retrieval failures plus random controls instead.
- The **multi-factor set is small**, and both of the two measured regressions
  are in it.
- The unanswerable set has {{eval.set_size.unanswerable}} verified questions, one short of its target,
  so every rate measured on it has a wide interval.

## Corpus limits

- **Research articles are filtered by licence.** Only reusable licences were
  included, so relevant papers are absent for licence reasons alone.
- **Trial records are not clinical guidance.** They describe what a study was
  registered to do, including its own entry rules.
- It is a **snapshot**, built {{index.built_at}}, with no live update.
- About a tenth of passages fall below the configured minimum length; the
  mechanism is identified and recorded rather than fixed.

## Performance limits

- Retrieval p95 is {{eval.latency.p95}}. The dominant cost is the re-scoring
  step, which does not grow with the corpus.
- Generation depends on an external model with a free-tier quota that cannot
  sustain real traffic.

## What the system gets wrong

{{eval.regression.rate}} of the questions that worked before the corpus grew
no longer retrieve their expected document. Both failures are multi-factor
questions where a general summary was displaced by a drug label for the exact
drug the question's marker implies - arguably better retrieval against a label
written when the corpus was much smaller.


> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.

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
