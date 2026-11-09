---
id: api
depth: large
title: "API reference"
summary: "Every endpoint, generated from the OpenAPI schema."
audience: "engineers"
last_verified: 2026-11-09
depends_on: []
---

Every response carries `request_id` and `index_version`. Errors share one
envelope: `error`, `message`, `details`, `request_id`, `retry_after_seconds`.

Auth is two roles behind hashed bearer tokens. With no tokens configured the
service runs in open viewer mode: query and browse are open, admin returns
403, and a warning is logged at startup. `Settings` refuses to start in
production without tokens.

> Educational and research tool. Not medical advice, not for diagnosis or
> treatment planning, and not clinically validated.
