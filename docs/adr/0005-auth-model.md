# ADR-0005: Two roles, hashed bearer tokens from the environment

**Status:** accepted - **Date:** 2026-11-07

## Context

There are two kinds of user: anyone who may query and browse, and an operator
who may read query logs and reload the index. The second set of endpoints
exposes query data and can swap the index out from under live traffic, so it
has to be closed off. Full identity management is a project in itself and is
not what this system is for.

## Decision

Two roles, `viewer` and `admin`, authenticated by bearer token.

- Tokens are configured as **SHA-256 hashes** in environment variables
  (`VIEWER_TOKEN_HASHES`, `ADMIN_TOKEN_HASHES`, comma-separated). The
  plaintext never exists in the repository, the image, or a config file.
- Comparison uses `hmac.compare_digest` against each configured hash, so the
  comparison cannot be used as a timing oracle to recover a token byte by
  byte.
- `admin` implies `viewer`.
- With no token hashes configured the API runs in **open viewer mode**: query
  and browse are allowed, admin endpoints return 403, and a warning is logged
  at startup. This keeps `docker compose up` usable for local development
  without shipping a default credential, because the failure mode of a default
  password is that it reaches production.

**Explicitly out of scope:** SSO, OIDC, SAML, per-user accounts, sessions,
refresh tokens, per-identity audit. There is no user model. A token identifies
a *role*, not a person, so "who ran this query" is not a question this system
can answer, and the admin page does not pretend otherwise.

## Consequences

- Rotating a token means changing an environment variable and restarting.
  Acceptable for two tokens; it would not be for twenty.
- **Rate limiting is per IP, not per token**, because a token is shared by
  everyone who holds it and is therefore not a useful identity for quota
  purposes.
- Anyone with the admin token can trigger an index reload. That operation is
  built to be safe regardless of who calls it - atomic swap, readiness check
  before promotion, old version keeps serving if the new one fails - rather
  than relying on the caller being careful.
