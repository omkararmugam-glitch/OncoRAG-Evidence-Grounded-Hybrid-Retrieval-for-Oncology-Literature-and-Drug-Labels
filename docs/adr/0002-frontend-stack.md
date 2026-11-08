# ADR-0002: Vite + React + TypeScript, with a generated API client

**Status:** accepted - **Date:** 2026-11-07

## Context

Six pages, four of them dense tables and charts over API data: a
tier-sectioned answer with citation chips, a four-method retrieval comparison,
a per-chunk evidence trace, a server-paginated corpus browser, an evaluation
view carrying confidence intervals, and an admin operations view.

The hard constraint is invariant 2: **the UI never rewrites, trims, reorders
or hides generated text.** Refusals, tier headings, citations and enforced
disclaimers must render exactly as produced.

## Decision

Vite + React + TypeScript; TanStack Query for server state; React Router;
Tailwind with shadcn/ui primitives; Recharts for charts; and an API client
**generated from the OpenAPI schema** using `openapi-typescript`.

## Why generated rather than hand-written

A hand-written client restates the contract in a second language, and the
restatement drifts. The previous review of this project was almost entirely
documentation drift, and the response was to turn drift into a test failure
rather than a review finding. The same reasoning applies to a client:
`npm run api:check` regenerates the types and fails if they differ from the
committed file, so a backend response change cannot land without the frontend
types moving with it.

A generated, typed client also makes invariant 2 structurally easier to hold.
The answer arrives as a string and the component renders that string; there is
no transform step in which text could be helpfully "tidied".

## Consequences

- Server state is cached and invalidated by TanStack Query. No bespoke fetch
  layer and no global store. Query keys include filter and pagination state,
  so those become shareable URLs.
- Tailwind plus shadcn/ui supplies accessible primitives - focus management,
  ARIA roles, keyboard handling - without adopting a whole design system.
  WCAG AA contrast and keyboard navigation are checked by `axe` in Playwright
  on every page rather than asserted here.
- Recharts renders to SVG, which keeps the chart accessibility story simple
  (titles and descriptions, not canvas pixels).
- **Trade-off accepted:** generated types are verbose and have no domain
  helpers. Thin wrappers in `web/src/api/client.ts` add ergonomics without
  redefining any type.
