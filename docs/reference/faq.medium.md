---
id: faq
depth: medium
title: "Questions people ask"
summary: "Longer answers, with the measurement behind each."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [faq]
---

## Can it recommend a treatment?

No, and it is built not to. It reports what documents state, and interface and
reference copy are linted against advice phrasing. A treatment decision needs
a clinician with the full clinical picture.

## Why did it decline my question?

One of two layers declined, and the page says which. The relevance gate
compares the best passage's score against {{config.POOL_FLOOR}} before any
model is called; the grounding instruction declines after reading the
passages. On the unanswerable set the gate caught
{{eval.refusal.gate_only}} and the total was {{eval.refusal.end_to_end}}.

## Why do repeated runs differ?

Search is deterministic - the same question returns the same passages in the
same order every time. The writing step is a language model and its wording
varies. Measured over five questions run five times each, the set of cited
documents was identical in two of the five questions and agreement was 0.6 to
1.0 on the rest; the section headings were identical in all five.

## How current is it?

A snapshot built {{index.built_at}}, index version {{index.version}}. Nothing
updates live. If the corpus is rebuilt, the version changes and every number
on these pages needs re-measuring.

## Why does it cite a trial record for a treatment question?

Because a trial record matched the question's terms. The record says what a
study was registered to investigate; it is not evidence that the treatment
works, and the closing line for that tier says so.

## Can I see what it searched?

Yes. The Evidence trace page shows every passage considered, each of its
scores, which reached the writing step, and the gate's decision.

## Is it accurate?

The measured figures are on this page and the evaluation page, each with its
sample size: the full pipeline retrieved the expected document
{{eval.recall_at_5.hybrid_rerank}} of the time on hand-written questions. No
clinician has assessed whether the answers written from those passages are
clinically correct, and that gap is not something retrieval metrics can close.


> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
