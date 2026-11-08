# ADR-0004: Store a question hash by default, never raw text

**Status:** accepted - **Date:** 2026-11-07

## Context

This is a cancer-information tool with a free-text box. Users will type
personal health information into it - "my mother has stage IV pancreatic
cancer and she is 71" is exactly the shape of question the system exists to
answer. The operator meanwhile has a real need for query data: what is asked,
how often the gate refuses, where latency goes.

Those needs conflict, and the usual resolution - "log everything, we will be
careful with it" - puts the most sensitive text in the project into its least
protected store.

## Decision

**Default: store a SHA-256 hash of the normalized question, plus metadata.
Never the text.** Metadata means timestamp, question length, per-stage
latency, tier sections included, refusal kind, citation counts, cache hit,
model, index version and request id.

The hash supports "how often is this asked" and "did this question refuse last
time" without holding what was asked.

**Opt-in: `LOG_QUESTION_TEXT=true`** stores a redacted copy instead. Redaction
replaces email addresses, phone numbers, long digit runs (medical record and
card numbers), dates of birth and detectable person names with
`[REDACTED:kind]`. A retention job deletes rows older than
`LOG_RETENTION_DAYS`, default 30.

**Never, in either mode:** question text in application logs. Log records
carry the request id, the question hash and lengths. `tests/service/
test_privacy.py` fails if a known-sensitive string reaches a log record or a
stored row.

## Why redaction is the opt-in and not the baseline

Redaction is pattern matching, and it will miss things: an unusual name, a
rare condition that identifies someone within a small population, a narrative
that is identifying without containing a single matchable token. Treating it
as sufficient would make the default posture "we store health text and trust
the regexes". So not storing text is the default, and redaction is the
improvement available to an operator who has decided they need the text and
accepted what that means.

## Consequences

- The admin Operations page shows aggregates, and redacted question text only
  when text logging is enabled. With the default it shows hashes and counts -
  less useful, which is the intended trade.
- The first-use notice ("do not enter personal health information") is a
  mitigation, not a defence. The technical default has to be safe for the
  users who do not read it.
- Honouring a deletion request is possible only in text mode, and only by
  hash. Stated plainly rather than implied otherwise.
