---
id: corpus-and-sources
depth: medium
title: "The corpus: what is in it and where it came from"
summary: "Sources, licences, coverage and the gaps."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [corpus-and-sources]
---

## What is in it

{{corpus.by_tier}}

{{corpus.documents}} documents, {{corpus.chunks}} passages,
{{corpus.words}} words, covering {{corpus.cancer_types}} named cancer types.
No single kind of source is more than {{corpus.largest_tier_share}} of the
corpus and no single cancer type more than
{{corpus.largest_cancer_type_share}}, which was a deliberate balance target
rather than an accident of fetching.

## Where it came from

{{corpus.by_source}}

Every document keeps the URL it came from, and the Corpus page links to the
original.

## Licences

{{corpus.by_license}}

Research articles were included only where the licence permits reuse. Articles
under more restrictive licences were skipped, which means relevant papers are
missing for licence reasons alone - a real gap in coverage that has nothing to
do with their quality.

## Worked example

The tier column is where the corpus's shape becomes visible. Asking
*{{example.tiers.question}}* returns:

{{example.tiers.hybrid_rerank}}

A plain-language question surfaces patient-facing material; a question using
label vocabulary surfaces drug labels. Neither is configured - it falls out of
what the documents say.

## Keeping it honest

The projection the dashboard reads is rebuilt from the files, and the loader
refuses to activate a build whose passages do not line up with the search
index. That check exists because this project shipped a bug where 115
documents carried the wrong kind of source's text while every automated check
passed.

## Common confusions

- **"The corpus is comprehensive."** It is a sample, shaped by what is
  publicly available and reusable.
- **"Balanced means representative."** Balance was imposed so no one tier or
  cancer type dominates the measurements. It does not mirror disease
  incidence.
- **"A missing topic means it does not matter."** It usually means no
  reusable source covering it was fetched.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
