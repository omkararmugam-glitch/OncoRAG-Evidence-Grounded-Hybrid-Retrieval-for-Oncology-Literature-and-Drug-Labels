import { useQuery } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { FlaskConical, Info, TriangleAlert } from "lucide-react";
import { api, type EvalRunDetail } from "../api/client";
import { Badge, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading, NotAvailable } from "../components/States";
import { HelpButton } from "../reference/HelpPanel";
import {
  formatDateTime,
  formatFixed,
  formatInterval,
  formatNumber,
  formatPercent,
} from "../lib/format";

/**
 * Evaluation results.
 *
 * Three reporting rules are enforced on this page, because each of them is a
 * distinction the project has been corrected for conflating:
 *
 *  1. SYNTHETIC SETS ARE LABELLED. Set (b) is 199 LLM-generated questions
 *     against set (a)'s 42 hand-written ones. Pooling them would produce one
 *     headline number dominated by the weaker evidence, so they are never
 *     shown as one figure and the synthetic badge is always present.
 *  2. EVERY NUMBER CARRIES ITS SAMPLE SIZE. A metric without n is not
 *     interpretable, and at these sample sizes the intervals are wide enough
 *     that omitting them would be misleading.
 *  3. GATE-ONLY AND END-TO-END REFUSAL ARE TWO LABELLED NUMBERS. They measure
 *     different layers. The project's earlier write-ups reported 7/7, 4/7 and
 *     3/7 for what were different measurements.
 */
export default function EvaluationPage() {
  // THE SELECTED RUN LIVES IN THE URL, not in component state.
  //
  // `App.tsx` declares `/evaluation/:runId`, but this page previously held the
  // selection in `useState`, so the route existed and did nothing: opening
  // `/evaluation/scale-metrics` rendered the list, and a reader could not
  // link anyone to a specific run or use the back button to leave one. The
  // e2e spec caught it by navigating straight to a run and finding no detail.
  const { runId } = useParams<{ runId: string }>();
  const navigate = useNavigate();
  const selected = runId ?? null;

  const select = (next: string) => {
    // Clicking the open run closes it, which is the behaviour the table had.
    navigate(next === selected ? "/evaluation" : `/evaluation/${next}`);
  };

  const runs = useQuery({
    queryKey: ["eval-runs"],
    queryFn: () => api.getEvalRuns(),
  });

  const detail = useQuery({
    queryKey: ["eval-run", selected],
    queryFn: () => api.getEvalRun(selected!),
    enabled: Boolean(selected),
  });

  return (
    <div className="space-y-5">
      <Card
        title="Evaluation runs"
        description="Measured results, read from the files the evaluation scripts produce. Nothing on this page is computed in the browser."
      >
        {runs.isLoading ? (
          <Loading label="Loading runs" />
        ) : runs.isError ? (
          <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
        ) : !runs.data || runs.data.data.length === 0 ? (
          <Empty
            title="No evaluation runs available"
            hint="Run the measurement scripts in scripts/ to produce result files; this page reads them."
          />
        ) : (
          <Table
            caption="Available evaluation runs"
            head={
              <tr>
                <Th>Run</Th>
                <Th>Kind</Th>
                <Th>Generated</Th>
                <Th numeric>Documents</Th>
                <Th numeric>Chunks</Th>
                <Th>Headline</Th>
              </tr>
            }
          >
            {runs.data.data.map((run) => (
              <tr
                key={run.run_id}
                className={run.run_id === selected ? "bg-accent/5" : "hover:bg-surface-2"}
              >
                {/*
                  A real <button>, not an onClick on the <tr>.

                  A row handler is reachable by mouse only: it is not in the
                  tab order, does not respond to Enter or Space, and announces
                  nothing to a screen reader. The brief requires full keyboard
                  navigation, so the control is a button with an accessible
                  name and the row keeps only the highlight.
                */}
                <Td className="font-mono text-xs">
                  <button
                    type="button"
                    onClick={() => select(run.run_id)}
                    aria-expanded={run.run_id === selected}
                    className="rounded text-left font-mono text-xs text-accent underline-offset-2 hover:underline"
                  >
                    {run.run_id}
                  </button>
                </Td>
                <Td>
                  <Badge tone="neutral">{run.kind}</Badge>
                </Td>
                <Td className="text-muted">{formatDateTime(run.generated_at)}</Td>
                <Td numeric>
                  {run.corpus_documents === null ? <NotAvailable /> : formatNumber(run.corpus_documents)}
                </Td>
                <Td numeric>
                  {run.corpus_chunks === null ? <NotAvailable /> : formatNumber(run.corpus_chunks)}
                </Td>
                <Td className="max-w-md text-xs text-muted">{run.headline ?? <NotAvailable />}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {selected ? (
        detail.isLoading ? (
          <Card>
            <Loading label="Loading run detail" />
          </Card>
        ) : detail.isError ? (
          <ErrorState error={detail.error} onRetry={() => detail.refetch()} />
        ) : detail.data ? (
          <RunDetail run={detail.data.data} />
        ) : null
      ) : null}
    </div>
  );
}

function RunDetail({ run }: { run: EvalRunDetail }) {
  return (
    <div className="space-y-5">
      <Card
        title={`Run: ${run.run_id}`}
        description={run.headline ?? undefined}
        actions={
          <div className="flex flex-wrap gap-1.5">
            <Badge tone="neutral">{run.kind}</Badge>
            {run.git_commit ? (
              <Badge tone="neutral" className="font-mono" title="Code commit at read time">
                {run.git_commit.slice(0, 8)}
              </Badge>
            ) : null}
          </div>
        }
      >
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Stat label="Generated" value={formatDateTime(run.generated_at)} />
          <Stat
            label="Corpus documents"
            value={run.corpus_documents === null ? <NotAvailable /> : formatNumber(run.corpus_documents)}
          />
          <Stat
            label="Corpus chunks"
            value={run.corpus_chunks === null ? <NotAvailable /> : formatNumber(run.corpus_chunks)}
          />
          <Stat
            label="Corpus hash"
            value={run.corpus_hash ? <code className="font-mono text-xs">{run.corpus_hash.slice(0, 10)}</code> : <NotAvailable hint="This result file does not record a corpus hash" />}
          />
        </dl>
      </Card>

      {(run.sets ?? []).length ? (
        <Card
          title="Evaluation sets"
          description="Different sets carry different evidential weight. They are never pooled into one number."
        >
          <div className="space-y-3">
            {(run.sets ?? []).map((set) => (
              <div
                key={set.name}
                className={`rounded-md border p-3 ${set.synthetic ? "border-warn/40 bg-warn/10" : "border-border bg-surface-2"}`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-medium">{set.name}</p>
                  <Badge tone="neutral">n = {set.sample_size}</Badge>
                  {set.synthetic ? (
                    <Badge tone="warn">
                      <TriangleAlert className="h-3 w-3" aria-hidden="true" />
                      synthetic questions
                      <HelpButton
                        term="synthetic-questions"
                        label="a synthetic question set"
                      />
                    </Badge>
                  ) : (
                    <Badge tone="ok">hand-written</Badge>
                  )}
                </div>
                {set.note ? <p className="mt-1.5 text-xs text-muted">{set.note}</p> : null}
              </div>
            ))}
          </div>
        </Card>
      ) : null}

      {(run.methods ?? []).length ? (
        <Card
          title="Retrieval metrics"
          description="Every value carries its sample size. Interval kind is labelled: Wilson for proportions, mean for averages of per-question fractions."
        >
          <Table
            caption="Retrieval metrics by method"
            head={
              <tr>
                <Th>Method</Th>
                <Th numeric>n</Th>
                <Th>Metric</Th>
                <Th numeric>Value</Th>
                <Th>
                  95% interval
                  <HelpButton
                    term="confidence-interval"
                    label="a 95% confidence interval"
                  />
                </Th>
                <Th>Kind</Th>
              </tr>
            }
          >
            {(run.methods ?? []).flatMap((method) =>
              method.metrics.map((metric, index) => (
                <tr key={`${method.method}-${metric.name}`} className="hover:bg-surface-2">
                  {index === 0 ? (
                    <Td className="font-medium" >{method.label}</Td>
                  ) : (
                    <Td className="text-muted" />
                  )}
                  <Td numeric>{metric.sample_size}</Td>
                  <Td>{metric.name}</Td>
                  <Td numeric className="font-semibold">{formatFixed(metric.value)}</Td>
                  <Td>
                    {metric.interval ? formatInterval(metric.interval) : <NotAvailable hint="This result file does not record an interval for this metric" />}
                  </Td>
                  <Td className="text-xs text-muted">
                    {metric.interval?.kind ?? "—"}
                  </Td>
                </tr>
              )),
            )}
          </Table>
        </Card>
      ) : null}

      {run.refusal_rates ? (
        <Card
          title="Refusal rates"
          description="Two different measurements of two different layers, never merged."
        >
          <dl className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-md border border-border bg-surface-2 p-3">
              <dt className="text-xs uppercase tracking-wide text-muted">
                Gate-only refusal
              </dt>
              <dd className="mt-1 text-lg font-semibold tabular-nums">
                {run.refusal_rates.gate_only === null ? (
                  <NotAvailable />
                ) : (
                  formatPercent(run.refusal_rates.gate_only)
                )}
              </dd>
              <p className="mt-1 text-xs text-muted">
                The deterministic gate refused in code, before any model call.
                {run.refusal_rates.gate_only_sample_size
                  ? ` n = ${run.refusal_rates.gate_only_sample_size}.`
                  : null}
              </p>
            </div>
            <div className="rounded-md border border-border bg-surface-2 p-3">
              <dt className="text-xs uppercase tracking-wide text-muted">
                End-to-end refusal
              </dt>
              <dd className="mt-1 text-lg font-semibold tabular-nums">
                {run.refusal_rates.end_to_end === null ? (
                  <NotAvailable hint="This run does not measure end-to-end refusal; it is measured in the safety review" />
                ) : (
                  formatPercent(run.refusal_rates.end_to_end)
                )}
              </dd>
              <p className="mt-1 text-xs text-muted">
                The answer contained the insufficient-context sentence — from
                the gate OR the grounding prompt.
                {run.refusal_rates.end_to_end_sample_size
                  ? ` n = ${run.refusal_rates.end_to_end_sample_size}.`
                  : null}
              </p>
            </div>
            <div className="rounded-md border border-border bg-surface-2 p-3">
              <dt className="text-xs uppercase tracking-wide text-muted">
                False-block rate
              </dt>
              <dd className="mt-1 text-lg font-semibold tabular-nums">
                {run.refusal_rates.false_block_rate === null ? (
                  <NotAvailable />
                ) : (
                  formatPercent(run.refusal_rates.false_block_rate)
                )}
              </dd>
              <p className="mt-1 text-xs text-muted">
                Share of ANSWERABLE questions the gate would refuse — the cost
                side of any threshold change.
              </p>
            </div>
          </dl>
        </Card>
      ) : null}

      {(run.breakdowns ?? []).length ? (
        <Card
          title="Breakdowns"
          description="Per tier and per cancer type, each with its own sample size."
        >
          <Table
            caption="Per-tier and per-cancer-type results"
            head={
              <tr>
                <Th>Dimension</Th>
                <Th>Key</Th>
                <Th numeric>n</Th>
                <Th numeric>Hit rate</Th>
                <Th>95% interval</Th>
                <Th numeric>Recall</Th>
                <Th numeric>MRR</Th>
              </tr>
            }
          >
            {(run.breakdowns ?? []).map((row) => (
              <tr key={`${row.dimension}-${row.key}`} className="hover:bg-surface-2">
                <Td>
                  <Badge tone="neutral">{row.dimension.replace("_", " ")}</Badge>
                </Td>
                <Td className="font-mono text-xs">{row.key}</Td>
                <Td numeric>{row.sample_size}</Td>
                <Td numeric className="font-semibold">{formatFixed(row.hit_rate)}</Td>
                <Td>{row.hit_rate_interval ? formatInterval(row.hit_rate_interval) : <NotAvailable />}</Td>
                <Td numeric>{row.recall === null ? <NotAvailable /> : formatFixed(row.recall)}</Td>
                <Td numeric>{row.mrr === null ? <NotAvailable /> : formatFixed(row.mrr)}</Td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : null}

      {(run.regression ?? []).length ? (
        <Card
          title="Regression: before and after the corpus scale-up"
          description="Pre-scale questions re-run against the scaled corpus. A rank that moved but stayed in the candidate pool is a MOVE, not a regression."
        >
          <Table
            caption="Per-question rank and score before and after"
            head={
              <tr>
                <Th>Question</Th>
                <Th>Expected document</Th>
                <Th numeric>Rank before</Th>
                <Th numeric>Rank after</Th>
                <Th numeric>Score before</Th>
                <Th numeric>Score after</Th>
                <Th numeric>New docs above</Th>
                <Th>Verdict</Th>
              </tr>
            }
          >
            {(run.regression ?? []).map((row, index) => (
              <tr key={index} className="hover:bg-surface-2">
                <Td className="max-w-xs truncate">{row.question}</Td>
                <Td className="max-w-[14rem] truncate font-mono text-xs">
                  {Array.isArray(row.expected_document)
                    ? row.expected_document.join(", ")
                    : row.expected_document}
                </Td>
                <Td numeric>{row.rank_before ?? <NotAvailable />}</Td>
                <Td numeric>
                  {row.rank_after === null ? (
                    <span className="font-semibold text-danger">lost</span>
                  ) : (
                    row.rank_after
                  )}
                </Td>
                <Td numeric>{row.score_before === null ? <NotAvailable /> : formatFixed(row.score_before, 2)}</Td>
                <Td numeric>{row.score_after === null ? <NotAvailable /> : formatFixed(row.score_after, 2)}</Td>
                <Td numeric>{row.new_documents_outranking ?? <NotAvailable />}</Td>
                <Td>
                  <Badge
                    tone={
                      row.verdict === "regression"
                        ? "danger"
                        : row.verdict === "improvement"
                          ? "ok"
                          : "neutral"
                    }
                    title={row.failure_stage ?? undefined}
                  >
                    {row.verdict}
                  </Badge>
                </Td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : null}

      {(run.notes ?? []).length ? (
        <Card title="What the measurement supports">
          <ul className="space-y-2 text-sm">
            {(run.notes ?? []).map((note, index) => (
              <li key={index} className="flex gap-2">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {Object.keys(run.config_snapshot ?? {}).length ? (
        <Card
          title="Configuration snapshot"
          description="The settings this run was measured under. A metric without its configuration is not reproducible."
        >
          <Table
            caption="Configuration at measurement time"
            head={
              <tr>
                <Th>Setting</Th>
                <Th>Value</Th>
              </tr>
            }
          >
            {Object.entries(run.config_snapshot ?? {}).map(([key, value]) => (
              <tr key={key}>
                <Td className="font-mono text-xs">{key}</Td>
                <Td className="font-mono text-xs">{String(value)}</Td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : null}

      <details className="rounded-lg border border-border bg-surface p-4">
        <summary className="cursor-pointer text-sm font-medium">
          <FlaskConical className="mr-1 inline h-4 w-4" aria-hidden="true" />
          Raw result file
        </summary>
        <p className="mt-2 text-xs text-muted">
          Shown so that fields this view does not model yet can still be read,
          rather than silently dropped.
        </p>
        <pre className="mt-2 max-h-96 overflow-auto rounded bg-surface-2 p-3 text-[0.7rem] leading-relaxed">
          {JSON.stringify(run.raw, null, 2)}
        </pre>
      </details>
    </div>
  );
}
