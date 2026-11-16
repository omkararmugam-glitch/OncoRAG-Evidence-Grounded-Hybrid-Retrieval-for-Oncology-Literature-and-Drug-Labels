---
id: gates
depth: large
title: "The relevance gates"
summary: "Both gates, current values, calibration history and the trade-offs."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

## Gate 1: absolute pool floor

The reranked pool's top score must clear `POOL_FLOOR` =
{{config.POOL_FLOOR}}. Below it, the pipeline refuses in code and makes no
model call.

## Gate 2: relative margin

`RELATIVE_MARGIN` = {{config.RELATIVE_MARGIN}} with `ABSOLUTE_FLOOR` =
{{config.ABSOLUTE_FLOOR}}, active when `USE_RELATIVE_GATE` is
{{config.USE_RELATIVE_GATE}}. Legacy `RELEVANCE_THRESHOLD`
({{config.RELEVANCE_THRESHOLD}}) is read only when the relative gate is off.

## Tier gate

Per-tier: `TIER_RELEVANCE_THRESHOLD` = {{config.TIER_RELEVANCE_THRESHOLD}}. A
tier whose best passage misses it earns no heading. Not a refusal - a
structural decision about the answer.

## Measured behaviour

| | At {{config.POOL_FLOOR}} |
|---|---|
| False-block rate | {{eval.gate.false_block_rate}} |
| Gate-only catch rate | {{eval.gate.gate_only_refusal_rate}} |
| Worst answerable question's top score | {{eval.gate.worst_answerable}} |

## The calibration did not transfer

Before the corpus grew, the floor sat ABOVE the worst answerable question and
blocked almost nothing. At {{eval.gate.measured_at}} it sits well BELOW it; the
measured rate is {{eval.gate.false_block_rate}}. The constant is identical and
the policy is not. Anyone reading `POOL_FLOOR = {{config.POOL_FLOOR}}` and
assuming it means what it meant on the small corpus would be wrong, and
nothing in the number says so. Earlier gate figures were measured on a much
smaller corpus and describe that corpus only.

## A strictly better floor, not adopted

A sweep found floors catching more unanswerable questions with no additional
measured false block. Applying the project's own margin rule - a multiple of the score sensitivity
that a formatting change was once observed to cause - leaves one candidate that
catches more of the unanswerable questions. Figures are in
`evaluation/results/gate_recalibration.json`.

It was not adopted, and the reason is a measurement the sweep cannot see: the
end-to-end review refused {{eval.refusal.end_to_end}} while the gate caught
{{eval.refusal.gate_only}}. Nothing unanswerable was answered at the current
floor, so moving it would have prevented about three model calls rather than
one wrong answer - a cost argument, paid for with a measurable increase in
false-block exposure. Full history in
`evaluation/results/relevance_gate_history.md`.

## Gates and the reranker

Both gates compare cross-encoder logits. With `USE_RERANKER` =
{{config.USE_RERANKER}} turned off there are no logits, so the gates stand
down - fused RRF scores are about 0.03 for everything and carry no absolute
meaning, so gating on them would be arbitrary.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
