---
id: tiers
depth: medium
title: "Working with the kinds of source"
summary: "What each tier is good for, and what it cannot tell you."
audience: "someone using the tool seriously"
last_verified: 2026-11-09
depends_on: [tiers]
---

## The tiers, and what each is for

{{corpus.by_tier}}

- **Patient-facing** material is the plain-language layer. Suited to
  orientation; least detailed.
- **Clinical reference** is health-professional summaries and drug labels.
  Most detailed on established practice and on specific dosing and warnings.
- **Research literature** is individual open-access papers. A single study,
  not settled practice, and only included where the licence permits reuse.
- **Clinical trials** are registry records: what a study was registered to
  do, including the entry rules it set for itself. Not findings, and not
  guidance.
- **Wikipedia** is general background for orientation only.

## Worked example

Asking *{{example.tiers.question}}* returns, with the full pipeline:

{{example.tiers.hybrid_rerank}}

Note the tier column. A question phrased in plain language tends to surface
patient-facing material first, which is the behaviour you would want.

## How a tier earns a heading

Tier selection happens after re-scoring. Each tier's best passage is compared
against {{config.TIER_RELEVANCE_THRESHOLD}}; a tier that clears it earns a
heading and contributes text, and a tier that does not is dropped entirely.
The Evidence trace page lists the dropped tiers with their scores.

## Common confusions

- **"More tiers in an answer means a better answer."** It means more kinds of
  source had something above the threshold. A precise question about dosing
  should return one tier.
- **"A trial record describes a treatment that works."** It describes a study
  that was registered. The record's eligibility criteria are that study's own
  rules.
- **"Research literature is the strongest evidence here."** It is the most
  specific and the least settled. A single paper is one result.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not reviewed by a clinician.
