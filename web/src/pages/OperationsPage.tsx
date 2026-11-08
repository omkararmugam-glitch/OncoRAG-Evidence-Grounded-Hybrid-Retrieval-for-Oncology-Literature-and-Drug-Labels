import { useQuery } from "@tanstack/react-query";
import { Lock, ShieldCheck } from "lucide-react";
import { ApiError, api } from "../api/client";
import { Badge, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading, NotAvailable } from "../components/States";
import { formatDateTime, formatMs, formatNumber, formatPercent } from "../lib/format";

/**
 * Operations (admin).
 *
 * Everything on this page comes from `/admin/*`, which requires the admin
 * role. A 403 is rendered as an explanation of what is needed rather than as
 * an error, because an unauthorised viewer reaching this page has not done
 * anything wrong.
 *
 * Query text is absent by default and the page SAYS SO rather than showing
 * blank cells — a reader should be able to tell "we do not store this" from
 * "there is nothing to show".
 */
export default function OperationsPage() {
  const runtime = useQuery({
    queryKey: ["admin-runtime"],
    queryFn: () => api.getAdminRuntime(),
    refetchInterval: 15_000,
  });

  const queries = useQuery({
    queryKey: ["admin-queries"],
    queryFn: () => api.getAdminQueries({ window_hours: 24, limit: 50 }),
    refetchInterval: 30_000,
  });

  const feedback = useQuery({
    queryKey: ["admin-feedback"],
    queryFn: () => api.getAdminFeedback({ limit: 25 }),
  });

  const forbidden =
    (runtime.error instanceof ApiError && runtime.error.status === 403) ||
    (runtime.error instanceof ApiError && runtime.error.status === 401);

  if (forbidden) {
    return (
      <Card title="Operations">
        <div className="flex items-start gap-3 rounded-md border border-border bg-surface-2 p-4 text-sm">
          <Lock className="mt-0.5 h-5 w-5 shrink-0 text-muted" aria-hidden="true" />
          <div>
            <p className="font-medium">An admin token is required</p>
            <p className="mt-1 text-muted">
              This page shows query aggregates, the feedback queue and runtime
              state. Set an admin token with the button in the header. Viewer
              tokens can query and browse but cannot read logs or reload the
              index.
            </p>
            <p className="mt-2 text-xs text-muted">
              There is no user model: a token identifies a role, not a person,
              so this console cannot attribute a query to an individual.
            </p>
          </div>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {runtime.isLoading ? (
        <Card>
          <Loading label="Loading runtime state" />
        </Card>
      ) : runtime.isError ? (
        <ErrorState error={runtime.error} onRetry={() => runtime.refetch()} />
      ) : runtime.data ? (
        <RuntimePanel data={runtime.data.data as unknown as RuntimeShape} />
      ) : null}

      <Card
        title="Queries (last 24 hours)"
        description="Aggregated by question hash. Request-level rows are below."
      >
        {queries.isLoading ? (
          <Loading label="Loading query log" />
        ) : queries.isError ? (
          <ErrorState error={queries.error} onRetry={() => queries.refetch()} />
        ) : queries.data ? (
          <QueryPanel data={queries.data.data} />
        ) : null}
      </Card>

      <Card title="Feedback queue">
        {feedback.isLoading ? (
          <Loading label="Loading feedback" />
        ) : feedback.isError ? (
          <ErrorState error={feedback.error} onRetry={() => feedback.refetch()} />
        ) : feedback.data && feedback.data.data.total === 0 ? (
          <Empty
            title="No feedback yet"
            hint="Ratings submitted from the Ask page appear here, keyed by request id."
          />
        ) : feedback.data ? (
          <>
            <dl className="mb-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <Stat label="Total" value={formatNumber(feedback.data.data.total)} />
              {feedback.data.data.by_category.slice(0, 3).map((row) => (
                <Stat
                  key={row.category}
                  label={row.category.replace(/_/g, " ")}
                  value={formatNumber(row.count)}
                  hint={`mean rating ${row.mean_rating.toFixed(1)}`}
                />
              ))}
            </dl>
            <Table
              caption="Recent feedback"
              head={
                <tr>
                  <Th>When</Th>
                  <Th>Request</Th>
                  <Th numeric>Rating</Th>
                  <Th>Category</Th>
                  <Th>Comment (redacted)</Th>
                </tr>
              }
            >
              {feedback.data.data.recent.map((row) => {
                const item = row as Record<string, unknown>;
                return (
                  <tr key={String(item.id)}>
                    <Td className="text-muted">{formatDateTime(String(item.created_at))}</Td>
                    <Td className="font-mono text-xs">{String(item.request_id).slice(0, 12)}</Td>
                    <Td numeric>{String(item.rating)}</Td>
                    <Td>
                      <Badge tone="neutral">{String(item.category).replace(/_/g, " ")}</Badge>
                    </Td>
                    <Td className="max-w-sm text-xs text-muted">
                      {item.comment ? String(item.comment) : <NotAvailable hint="No comment supplied" />}
                    </Td>
                  </tr>
                );
              })}
            </Table>
          </>
        ) : null}
      </Card>

      <Card title="Metrics endpoint">
        <p className="text-sm text-muted">
          Prometheus metrics are exposed at{" "}
          <code className="font-mono">/metrics</code>, including per-stage
          retrieval latency histograms, refusal counts split by{" "}
          <code className="font-mono">gate</code> and{" "}
          <code className="font-mono">llm</code>, invalid-citation and
          appended-disclaimer counters, LLM error counts by kind, cache
          hit ratio and executor queue depth.
        </p>
      </Card>
    </div>
  );
}

interface RuntimeShape {
  mode: string;
  provider: string;
  model: string;
  llm_available: boolean;
  index_version: string;
  index_dir: string;
  documents: number;
  chunks: number;
  loaded_at: number;
  executor: Record<string, number>;
  executor_limits: Record<string, number>;
  cache: { enabled: boolean; available: boolean; ttl_seconds: number };
  privacy: { log_question_text: boolean; log_retention_days: number };
  rate_limits: { enabled: boolean; query_per_minute: number; read_per_minute: number };
}

function RuntimePanel({ data }: { data: RuntimeShape }) {
  const executor = data.executor ?? {};
  const rejected =
    Number(executor.rejected_queue_full ?? 0) + Number(executor.rejected_timeout ?? 0);

  return (
    <Card
      title="Runtime"
      description={`${data.provider}/${data.model} · index ${data.index_version}`}
      actions={
        <div className="flex flex-wrap gap-1.5">
          <Badge tone={data.mode === "full" ? "ok" : "warn"}>{data.mode}</Badge>
          {data.cache.available ? (
            <Badge tone="accent">cache on</Badge>
          ) : (
            <Badge tone="neutral" title="No Redis configured. Every request is a cache MISS.">
              cache off
            </Badge>
          )}
        </div>
      }
    >
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Documents" value={formatNumber(data.documents)} />
        <Stat label="Chunks" value={formatNumber(data.chunks)} />
        <Stat
          label="In flight"
          value={`${executor.in_flight ?? 0} / ${data.executor_limits.max_concurrency ?? "?"}`}
        />
        <Stat
          label="Queued"
          value={`${executor.queued ?? 0}`}
          hint={`capacity ${data.executor_limits.capacity ?? "?"}`}
        />
        <Stat label="Completed" value={formatNumber(executor.completed)} />
        <Stat
          label="Shed (503)"
          value={formatNumber(rejected)}
          hint={`${executor.rejected_queue_full ?? 0} full, ${executor.rejected_timeout ?? 0} timeout`}
        />
        <Stat label="Mean wait" value={formatMs(executor.mean_wait_ms)} />
        <Stat label="Mean run" value={formatMs(executor.mean_run_ms)} />
      </dl>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-md border border-border bg-surface-2 p-3 text-sm">
          <p className="flex items-center gap-1.5 font-medium">
            <ShieldCheck className="h-4 w-4 text-muted" aria-hidden="true" />
            Privacy posture
          </p>
          <ul className="mt-2 space-y-1 text-xs text-muted">
            <li>
              Question text stored:{" "}
              <strong className={data.privacy.log_question_text ? "text-warn" : "text-ok"}>
                {data.privacy.log_question_text ? "yes, redacted" : "no — hash only"}
              </strong>
            </li>
            <li>Retention: {data.privacy.log_retention_days} days</li>
            <li>
              Rate limits:{" "}
              {data.rate_limits.enabled
                ? `${data.rate_limits.query_per_minute}/min on ask, ${data.rate_limits.read_per_minute}/min on reads`
                : "disabled"}
            </li>
          </ul>
        </div>
        <div className="rounded-md border border-border bg-surface-2 p-3 text-sm">
          <p className="font-medium">Index</p>
          <ul className="mt-2 space-y-1 text-xs text-muted">
            <li>
              Version: <code className="font-mono">{data.index_version}</code>
            </li>
            <li className="break-all">
              Directory: <code className="font-mono">{data.index_dir}</code>
            </li>
            <li>Loaded: {formatDateTime(new Date(data.loaded_at * 1000).toISOString())}</li>
            <li>
              Language model:{" "}
              {data.llm_available ? (
                <span className="text-ok">available</span>
              ) : (
                <span className="text-warn">
                  unavailable — serving retrieval only
                </span>
              )}
            </li>
          </ul>
        </div>
      </div>
    </Card>
  );
}

function QueryPanel({
  data,
}: {
  data: Awaited<ReturnType<typeof api.getAdminQueries>>["data"];
}) {
  const refusals = data.refusals_by_kind ?? {};
  const total = data.total_queries || 1;

  return (
    <div className="space-y-4">
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Queries" value={formatNumber(data.total_queries)} />
        <Stat
          label="Refused by gate"
          value={formatNumber(refusals.gate ?? 0)}
          hint={formatPercent((100 * (refusals.gate ?? 0)) / total)}
        />
        <Stat
          label="Refused by model"
          value={formatNumber(refusals.llm ?? 0)}
          hint={formatPercent((100 * (refusals.llm ?? 0)) / total)}
        />
        <Stat
          label="Answered"
          value={formatNumber(refusals.none ?? 0)}
          hint={formatPercent((100 * (refusals.none ?? 0)) / total)}
        />
      </dl>

      {!data.text_logging_enabled ? (
        <p
          role="note"
          className="rounded-md border border-border bg-surface-2 p-3 text-xs text-muted"
        >
          Question text is <strong>not stored</strong> in this deployment, so
          the question columns below are intentionally empty. Only a one-way
          hash plus timing metadata is kept. Enabling{" "}
          <code className="font-mono">CONSOLE_LOG_QUESTION_TEXT</code> stores a
          redacted copy instead.
        </p>
      ) : null}

      {data.aggregates.length === 0 ? (
        <Empty title="No queries in this window" />
      ) : (
        <>
          <h3 className="text-sm font-medium">Most asked</h3>
          <Table
            caption="Query aggregates by question hash"
            head={
              <tr>
                <Th>Question hash</Th>
                <Th>Question</Th>
                <Th numeric>Times</Th>
                <Th numeric>Refusal rate</Th>
                <Th numeric>Mean latency</Th>
                <Th>Last asked</Th>
              </tr>
            }
          >
            {data.aggregates.map((row) => (
              <tr key={row.question_hash} className="hover:bg-surface-2">
                <Td className="font-mono text-xs">{row.question_hash.slice(0, 12)}</Td>
                <Td className="max-w-sm truncate">
                  {row.question_text ?? (
                    <NotAvailable hint="Text logging is disabled; only the hash is stored" />
                  )}
                </Td>
                <Td numeric>{row.times_asked}</Td>
                <Td numeric>{formatPercent(100 * row.refusal_rate)}</Td>
                <Td numeric>{formatMs(row.mean_total_ms)}</Td>
                <Td className="text-muted">{formatDateTime(row.last_asked)}</Td>
              </tr>
            ))}
          </Table>

          <h3 className="mt-4 text-sm font-medium">Recent requests</h3>
          <Table
            caption="Recent query log rows"
            head={
              <tr>
                <Th>When</Th>
                <Th>Request</Th>
                <Th>Mode</Th>
                <Th>Refused by</Th>
                <Th numeric>Citations</Th>
                <Th numeric>Invalid</Th>
                <Th numeric>Notices added</Th>
                <Th>Cache</Th>
                <Th numeric>Latency</Th>
              </tr>
            }
          >
            {data.recent.map((row) => (
              <tr key={row.id} className="hover:bg-surface-2">
                <Td className="text-muted">{formatDateTime(row.created_at)}</Td>
                <Td className="font-mono text-xs">{row.request_id.slice(0, 10)}</Td>
                <Td>
                  <Badge tone={row.mode === "full" ? "neutral" : "warn"}>{row.mode}</Badge>
                </Td>
                <Td>
                  {row.refused_by === "none" ? (
                    <span className="text-muted">—</span>
                  ) : (
                    <Badge tone={row.refused_by === "gate" ? "accent" : "warn"}>
                      {row.refused_by}
                    </Badge>
                  )}
                </Td>
                <Td numeric>{row.citation_count}</Td>
                <Td numeric>
                  {row.invalid_citation_count > 0 ? (
                    <span className="font-semibold text-danger">
                      {row.invalid_citation_count}
                    </span>
                  ) : (
                    0
                  )}
                </Td>
                <Td numeric>{row.disclaimers_added_count}</Td>
                <Td>{row.cache_hit ? <Badge tone="accent">hit</Badge> : <span className="text-muted">miss</span>}</Td>
                <Td numeric>{formatMs(row.total_ms)}</Td>
              </tr>
            ))}
          </Table>
        </>
      )}
    </div>
  );
}
