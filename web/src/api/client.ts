/**
 * Thin, typed wrappers over the generated schema.
 *
 * THIS FILE ADDS ERGONOMICS, NEVER TYPES. Every request and response type is
 * imported from `schema.d.ts`, which is generated from the OpenAPI document
 * (docs/adr/0002-frontend-stack.md). Declaring a type here would create a
 * second definition that can drift from the server - the exact failure the
 * generated client exists to prevent, and `npm run api:check` fails the build
 * if the generated file is stale.
 *
 * The token is read from sessionStorage, never bundled. Invariant 3: no
 * secrets in the frontend or the repo. `VITE_` variables are compiled into the
 * bundle and are readable by anyone who loads the page, so a token must never
 * be one.
 */
import type { components, paths } from "./schema";

export type QueryRequest =
  paths["/api/v1/query"]["post"]["requestBody"]["content"]["application/json"];
export type QueryResponse = components["schemas"]["QueryResponse"];
export type RetrieveRequest =
  paths["/api/v1/retrieve"]["post"]["requestBody"]["content"]["application/json"];
export type RetrieveResponse = components["schemas"]["RetrieveResponse"];
export type FeedbackRequest = components["schemas"]["FeedbackRequest"];
export type FeedbackResponse = components["schemas"]["FeedbackResponse"];
export type DocumentSummary = components["schemas"]["DocumentSummary"];
export type DocumentDetail = components["schemas"]["DocumentDetail"];
export type ChunkDetail = components["schemas"]["ChunkDetail"];
export type CorpusStats = components["schemas"]["CorpusStatsResponse"];
export type EvalRunSummary = components["schemas"]["EvalRunSummary"];
export type EvalRunDetail = components["schemas"]["EvalRunDetail"];
export type AdminQueries = components["schemas"]["AdminQueriesResponse"];
export type AdminFeedback = components["schemas"]["AdminFeedbackResponse"];
export type ReadinessResponse = components["schemas"]["ReadinessResponse"];
export type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];
export type RetrievedItem = components["schemas"]["RetrievedItem"];
export type RankMovement = components["schemas"]["RankMovement"];
export type ContextBlockRef = components["schemas"]["ContextBlockRef"];
export type ExplainRequest = components["schemas"]["ExplainRequest"];
export type ExplainResponse = components["schemas"]["ExplainResponse"];
export type ExplainPassage = components["schemas"]["ExplainPassage"];
export type GlossaryList = components["schemas"]["GlossaryList"];
export type GlossaryTerm = components["schemas"]["GlossaryTerm"];
export type UsageResponse = components["schemas"]["UsageResponse"];
export type UsageGroup = components["schemas"]["UsageGroup"];
export type RetrievalMethod = "bm25" | "vector" | "hybrid" | "hybrid_rerank";

const BASE = "/api/v1";
const SESSION_KEY = "clinicalrag.session";

/**
 * A random id for this browser tab, used only to meter language-model
 * summaries per session. Not an identity and not stored beyond the tab.
 */
export function getSessionId(): string {
  try {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = (globalThis.crypto?.randomUUID?.() ?? `s${Date.now()}${Math.random()}`).replace(/[^a-zA-Z0-9-]/g, "");
      sessionStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch {
    return "anonymous-session";
  }
}
const TOKEN_KEY = "clinicalrag.token";

export function setToken(token: string | null): void {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* private browsing can throw; the app works without a stored token */
  }
}

export function getToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

/**
 * An API failure carrying the server's envelope.
 *
 * `requestId` is kept on the error so the UI can show it: "quote this id" is
 * only useful advice if the id is actually on screen when something fails.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | undefined;
  readonly retryAfterSeconds: number | undefined;
  readonly details: { field?: string | null; message: string }[];

  constructor(status: number, envelope: Partial<ErrorEnvelope>, fallback: string) {
    super(envelope.message || fallback);
    this.name = "ApiError";
    this.status = status;
    this.code = envelope.error ?? "internal_error";
    this.requestId = envelope.request_id ?? undefined;
    this.retryAfterSeconds = envelope.retry_after_seconds ?? undefined;
    this.details = envelope.details ?? [];
  }

  /** True when retrying later is the right response rather than a fix. */
  get isTransient(): boolean {
    return this.status === 429 || this.status === 503;
  }
}

export interface ApiResult<T> {
  data: T;
  requestId: string | null;
  indexVersion: string | null;
  cacheStatus: "HIT" | "MISS" | null;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<ApiResult<T>> {
  const token = getToken();
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${BASE}${path}`, { ...init, headers });

  if (!response.ok) {
    let envelope: Partial<ErrorEnvelope> = {};
    try {
      envelope = (await response.json()) as Partial<ErrorEnvelope>;
    } catch {
      /* a non-JSON error body (a proxy 502, say) still produces an ApiError */
    }
    throw new ApiError(
      response.status,
      envelope,
      `Request failed with status ${response.status}`,
    );
  }

  const cache = response.headers.get("X-Cache");
  return {
    data: (await response.json()) as T,
    requestId: response.headers.get("X-Request-ID"),
    indexVersion: response.headers.get("X-Index-Version"),
    cacheStatus: cache === "HIT" || cache === "MISS" ? cache : null,
  };
}

function queryString(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  postQuery: (body: QueryRequest) =>
    request<QueryResponse>("/query", { method: "POST", body: JSON.stringify(body) }),

  postRetrieve: (body: RetrieveRequest) =>
    request<RetrieveResponse>("/retrieve", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  postExplain: (body: ExplainRequest) =>
    request<ExplainResponse>("/explain", {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "X-Session-Id": getSessionId() },
    }),

  getGlossary: () => request<GlossaryList>("/glossary"),

  getGlossaryTerm: (term: string) =>
    request<GlossaryTerm>(`/glossary/${encodeURIComponent(term)}`),

  postFeedback: (body: FeedbackRequest) =>
    request<FeedbackResponse>("/feedback", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getDocuments: (params: {
    page?: number;
    page_size?: number;
    tier?: string;
    cancer_type?: string;
    source?: string;
    license?: string;
    search?: string;
    sort?: string;
    order?: string;
  }) =>
    request<{
      items: DocumentSummary[];
      meta: components["schemas"]["PageMeta"];
      request_id: string;
      index_version: string;
    }>(`/documents${queryString(params)}`),

  getDocument: (documentId: string) =>
    request<DocumentDetail>(`/documents/${documentId}`),

  getDocumentChunks: (documentId: string, params: { page?: number; page_size?: number }) =>
    request<{
      items: ChunkDetail[];
      meta: components["schemas"]["PageMeta"];
      request_id: string;
      index_version: string;
    }>(`/documents/${documentId}/chunks${queryString(params)}`),

  getChunk: (chunkId: string) => request<ChunkDetail>(`/chunks/${chunkId}`),

  getCorpusStats: () => request<CorpusStats>("/corpus/stats"),

  getCorpusFacets: () =>
    request<{
      tiers: string[];
      cancer_types: string[];
      sources: string[];
      licenses: string[];
    }>("/corpus/facets"),

  getEvalRuns: () => request<EvalRunSummary[]>("/eval/runs"),

  getEvalRun: (runId: string) => request<EvalRunDetail>(`/eval/runs/${runId}`),

  getAdminQueries: (params: { window_hours?: number; limit?: number }) =>
    request<AdminQueries>(`/admin/queries${queryString(params)}`),

  getAdminFeedback: (params: { limit?: number }) =>
    request<AdminFeedback>(`/admin/feedback${queryString(params)}`),

  getUsage: (params: { window_hours?: number }) =>
    request<UsageResponse>(`/usage${queryString(params)}`),

  getAdminRuntime: () => request<Record<string, unknown>>("/admin/runtime"),

  postReloadIndex: (body: { index_dir?: string; expected_version?: string }) =>
    request<components["schemas"]["ReloadIndexResponse"]>("/admin/reload-index", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  /** Readiness is fetched from outside the versioned prefix. */
  getReadiness: async (): Promise<ApiResult<ReadinessResponse>> => {
    const response = await fetch("/readyz", { headers: { Accept: "application/json" } });
    // 503 from /readyz is the DOCUMENTED not-ready response and carries a
    // usable body, so it is not treated as an error - the UI needs the
    // component list to say WHAT is not ready.
    const data = (await response.json()) as ReadinessResponse;
    return {
      data,
      requestId: response.headers.get("X-Request-ID"),
      indexVersion: response.headers.get("X-Index-Version"),
      cacheStatus: null,
    };
  },
};
