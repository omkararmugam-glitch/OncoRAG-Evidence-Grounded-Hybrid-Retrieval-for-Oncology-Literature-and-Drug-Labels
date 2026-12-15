import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page, Route } from "@playwright/test";

// Loaded with `readFileSync` rather than `import ... from "./x.json"`.
// Playwright runs these specs through an ESM loader that requires an import
// attribute (`with { type: "json" }`) for JSON modules; reading the file is
// simpler, needs no loader support, and makes it obvious that these are data
// files produced by a generator rather than modules.
const FIXTURE_DIR = join(dirname(fileURLToPath(import.meta.url)), "fixtures");

function fixture<T = Record<string, unknown>>(name: string): T {
  return JSON.parse(readFileSync(join(FIXTURE_DIR, `${name}.json`), "utf-8")) as T;
}

const adminQueries = fixture("admin_queries");
const adminRuntime = fixture("admin_runtime");
const corpusFacets = fixture("corpus_facets");
const corpusStats = fixture<{ documents: number; chunks: number }>("corpus_stats");
const documentDetail = fixture("document_detail");
const documents = fixture<{
  items: { document_id: string; license: string | null; source: string | null }[];
  meta: { total_items: number };
}>("documents");
const evalRuns = fixture<{ run_id: string; kind: string; headline: string | null }[]>("eval_runs");
const feedback = fixture("feedback");
const explainMedium = fixture("explain_medium");
const explainLarge = fixture("explain_large");
const explainMediumSummary = fixture("explain_medium_summary");
const explainTerm = fixture("explain_term_medium");
const glossary = fixture("glossary");
const glossaryDefined = fixture("glossary_term_defined");
const glossaryUndefined = fixture("glossary_term_undefined");
// The two fields the specs read off the answer fixture are named here so the
// spec is type-checked rather than asserting against `unknown`.
// The shape the specs read. Only the fields they touch are declared: the
// payload is much larger, and typing all of it here would duplicate
// web/src/api/schema.d.ts, which is already generated from the schema.
interface QueryFixture {
  question: string;
  answer_markdown: string;
  request_id: string;
  context_blocks: { number: number; chunk_id: string }[];
  retrieved: { chunk: { title: string; chunk_id: string } }[];
}

const queryAnswer = fixture<QueryFixture>("query_answer");
const queryRefusal = fixture<QueryFixture>("query_refusal");
const queryRetrievalOnly = fixture<QueryFixture>("query_retrieval_only");
const readyz = fixture<{ index_version: string }>("readyz");
const evalRunDetail = fixture<{ sets: { name: string; synthetic: boolean }[] }>(
  "eval_run_detail",
);
const evalRunId = fixture<{ run_id: string }>("eval_run_id");
const retrieveAll = fixture<{
  methods: { method: string; label: string }[];
  rank_movement: { ranks: Record<string, number | null> }[];
}>("retrieve_all");

/**
 * API fixtures for the end-to-end specs.
 *
 * THESE ARE GENERATED, NOT WRITTEN. `python scripts/dump_e2e_fixtures.py`
 * builds the real FastAPI app with the same fakes the Python API tests use,
 * calls every endpoint, and records what the real handlers returned into
 * ./fixtures/*.json. Do not hand-edit those files; regenerate them.
 *
 * WHY. The first version of this file WAS hand-written from the OpenAPI
 * schema, and it was wrong three times: it omitted a required field
 * (`ReadinessResponse.components`), it wrapped a bare array in a pagination
 * envelope (`GET /eval/runs` returns a plain list), and it invented key names
 * for the corpus stats (`documents_by_tier` where the API returns `tiers`).
 * Each mistake rendered a blank page and produced a wall of failing specs
 * that said nothing about the UI. A literal object in a test file is checked
 * against nothing, so the only way to be sure of the shape is to have the
 * server produce it.
 *
 * Generating them also found a real 500: `GET /api/v1/eval/runs` was sorting
 * a mixture of offset-naive and offset-aware datetimes read out of the
 * evaluation result files. The Python API tests missed it because they fake
 * the evaluation repository; this harness reads the real files.
 *
 * WHY THE API IS STUBBED AT ALL. These specs test the browser: routing,
 * rendering, keyboard navigation, refusal display, accessibility. A real
 * backend would add a 2.4 GB model load and a non-deterministic language
 * model to every run. The API's own behaviour is covered by
 * `tests/console/test_api.py` and its agreement with the pipeline by
 * `tests/console/test_parity.py`, which is stricter than an e2e run could be.
 */

export const INDEX_VERSION: string = readyz.index_version;

export const ANSWER_RESPONSE = queryAnswer;
export const EXPLAIN_MEDIUM = explainMedium;
export const EXPLAIN_LARGE = explainLarge;
export const EXPLAIN_MEDIUM_SUMMARY = explainMediumSummary;
export const REFUSAL_RESPONSE = queryRefusal;
export const RETRIEVAL_ONLY_RESPONSE = queryRetrievalOnly;
export const RETRIEVE_RESPONSE = retrieveAll;
export const DOCUMENTS_RESPONSE = documents;
export const CORPUS_STATS_RESPONSE = corpusStats;
export const EVAL_RUNS_RESPONSE = evalRuns;
export const READYZ_RESPONSE = readyz;
export const EVAL_RUN_DETAIL = evalRunDetail;
export const EVAL_RUN_ID: string = evalRunId.run_id;

function json(route: Route, body: unknown, headers: Record<string, string> = {}) {
  return route.fulfill({
    status: 200,
    contentType: "application/json",
    headers: { "X-Request-ID": "e2e0000000000000", "X-Cache": "MISS", ...headers },
    body: JSON.stringify(body),
  });
}

/**
 * Install the fixtures.
 *
 * `queryResponse` picks the answer, refusal or retrieval-only variant without
 * re-declaring every other route. `adminAuthorized` decides whether the
 * Operations page sees data or the 403 an unauthenticated viewer gets - both
 * are states the page must handle, and both are specced.
 */
export async function mockApi(
  page: Page,
  options: {
    queryResponse?: unknown;
    adminAuthorized?: boolean;
    /** The server started with ALLOW_EXPERIMENTAL=1: the local model is offered. */
    experimental?: boolean;
    explainStatus?: number;
    /** Replace the expansion a spec gets for a request; return undefined to use the fixture. */
    explainResponse?: (body: { depth?: string; summary?: boolean; term?: string }) => unknown;
  } = {},
): Promise<void> {
  const queryBody = options.queryResponse ?? ANSWER_RESPONSE;

  await page.route("**/readyz", (route) =>
    json(route, options.experimental ? { ...readyz, experimental_providers: ["ollama"] } : readyz),
  );
  await page.route("**/healthz", (route) => json(route, { status: "ok" }));
  await page.route("**/api/v1/query", (route) => json(route, queryBody));
  await page.route("**/api/v1/retrieve", (route) => json(route, retrieveAll));
  await page.route("**/api/v1/corpus/stats**", (route) => json(route, corpusStats));
  await page.route("**/api/v1/corpus/facets**", (route) => json(route, corpusFacets));
  await page.route("**/api/v1/documents/**/chunks**", (route) =>
    json(route, { items: [], total: 0, page: 1, page_size: 25, pages: 0 }),
  );
  await page.route("**/api/v1/documents/*", (route) => json(route, documentDetail));
  await page.route("**/api/v1/documents**", (route) => json(route, documents));
  // ONE handler for both the list and the detail, dispatching on the path.
  //
  // Two handlers would work only by accident: Playwright matches route
  // handlers in REVERSE registration order, so whichever of
  // `**/api/v1/eval/runs**` and `**/api/v1/eval/runs/*` was added last wins
  // for `/eval/runs/<id>`. When the list won, the detail page received an
  // ARRAY, read `run.sets` off it as undefined, and rendered an empty set
  // list - no crash, no error, just a missing "synthetic questions" badge.
  // Dispatching here removes the ordering dependency rather than relying on
  // getting it the right way round.
  // A REGEXP, not a glob, and one handler for both the list and the detail.
  //
  // Two separate glob patterns would be wrong twice over. First, Playwright
  // matches route handlers in REVERSE registration order, so whichever of
  // `.../runs**` and `.../runs/*` was added last would win for
  // `/eval/runs/<id>`, and when the list won the detail page received an
  // ARRAY, read `run.sets` off it as undefined and rendered an empty set list
  // - no crash, no error, just a missing badge. Second, and the reason the
  // single-glob version then failed: a trailing `**` in a Playwright glob
  // does NOT cross a `/` when it follows a non-separator character, so
  // `**/api/v1/eval/runs**` matches the list and never the detail. The
  // handler was simply not called, the request went to the preview server's
  // dead `/api` proxy, and the page showed "Request failed with status 500".
  //
  // A regexp makes both the path and the optional id explicit.
  await page.route(/\/api\/v1\/eval\/runs(\/[^/?]+)?(\?.*)?$/, (route) => {
    const path = new URL(route.request().url()).pathname;
    const isDetail = /\/eval\/runs\/[^/]+$/.test(path);
    return json(route, isDetail ? evalRunDetail : evalRuns);
  });
  await page.route("**/api/v1/feedback", (route) => json(route, feedback));
  await page.route("**/api/v1/usage**", (route) => {
    const group = (name: string) => ({
      name, requests: 4, answer_cache_hits: 1, model_calls: 3, input_tokens: 9000, output_tokens: 700,
      estimated_cost_usd: 0, latency_p50_ms: 1200, latency_p95_ms: 4000, model_cache_hit_rate: 0.333,
      provider_failed_rate: 0, retries: 0,
    });
    return json(route, {
      window_hours: 24, total: group("all"), by_mode: [group("classic")], by_provider: [group("gemini")],
      truncated: false, request_id: "e2e0000000000000",
    });
  });

  // Depth control. One handler dispatches on the request body so every depth
  // is served; `explainStatus` lets a spec force a failure.
  await page.route("**/api/v1/explain", (route) => {
    if (options.explainStatus) {
      return route.fulfill({
        status: options.explainStatus,
        contentType: "application/json",
        body: JSON.stringify({
          error: options.explainStatus === 429 ? "rate_limited" : "internal_error",
          message: options.explainStatus === 429 ? "Too many requests." : "Something went wrong.",
          details: [],
          request_id: "e2e0000000000020",
          retry_after_seconds: 20,
        }),
      });
    }
    const body = JSON.parse(route.request().postData() ?? "{}") as {
      depth?: string;
      summary?: boolean;
      term?: string;
    };
    const custom = options.explainResponse?.(body);
    if (custom !== undefined) return json(route, custom);
    if (body.term) return json(route, explainTerm);
    if (body.summary) return json(route, explainMediumSummary);
    return json(route, body.depth === "large" ? explainLarge : explainMedium);
  });
  await page.route(/\/api\/v1\/glossary(\/[^?]*)?(\?.*)?$/, (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname);
    if (/\/glossary\/[^/]+/.test(path)) {
      return json(route, /ECOG/i.test(path) ? glossaryUndefined : glossaryDefined);
    }
    return json(route, glossary);
  });

  if (options.adminAuthorized) {
    await page.route("**/api/v1/admin/runtime**", (route) => json(route, adminRuntime));
    await page.route("**/api/v1/admin/queries**", (route) => json(route, adminQueries));
    await page.route("**/api/v1/admin/feedback**", (route) =>
      json(route, { total: 0, by_category: [], recent: [] }),
    );
  } else {
    // What a viewer without an admin token actually gets. The Operations page
    // has to explain that rather than show an error page.
    await page.route("**/api/v1/admin/**", (route) =>
      route.fulfill({
        status: 403,
        contentType: "application/json",
        body: JSON.stringify({
          error: "forbidden",
          message: "This endpoint requires the admin role.",
          details: [],
          request_id: "e2e0000000000010",
          retry_after_seconds: null,
        }),
      }),
    );
  }
}
