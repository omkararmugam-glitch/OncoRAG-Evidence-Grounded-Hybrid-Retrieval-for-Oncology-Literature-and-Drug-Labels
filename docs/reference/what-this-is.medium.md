---
id: what-this-is
depth: medium
title: "What this is, and what it does with your question"
summary: "The five steps between a question and an answer, and what each costs."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [what-this-is]
---

## What happens to a question

Five things happen, in order, and the dashboard will show you all of them.

1. **Split, if needed.** A question naming several clinical factors is broken
   into parts by a fixed rule, and each part is searched separately.
2. **Search twice.** Keyword search and meaning-based search run over
   {{corpus.chunks}} passages independently.
3. **Merge.** The two ranked lists are combined by position, not by score.
4. **Re-score the shortlist.** A slower model reads the question and each
   shortlisted passage together and re-orders them. This is the most
   expensive step at {{eval.latency.stage.rerank}}.
5. **Write, or decline.** If the best passage is not close enough, the code
   declines before any writing happens. Otherwise the surviving passages are
   numbered and a language model writes from those passages only.

The whole search half takes {{eval.latency.p95}}.

## Worked example

Asking *{{example.tiers.question}}* returns these passages, with the full
pipeline:

{{example.tiers.hybrid_rerank}}

Those are the passages an answer would be written from, and the tier column is
what the answer's headings are built from.

## What it costs to use

Searching costs local computation only. Writing an answer costs one call to an
external language model, which is rate-limited. The Compare page uses search
only, which is why it is the page to explore freely.

If no language model is available the tool shows the passages with a notice
saying no answer was written. That is a supported mode, not an error.

## Common confusions

- **"It is reading the internet."** It is not. It searches a fixed snapshot of
  {{corpus.documents}} documents built on {{index.built_at}}.
- **"The answer is the system's opinion."** The answer is a summary of the
  numbered passages shown beneath it, and every sentence should point at one.
- **"A refusal means the question was bad."** It usually means the corpus does
  not cover it. The two refusal layers are reported separately so you can tell
  which one declined.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
