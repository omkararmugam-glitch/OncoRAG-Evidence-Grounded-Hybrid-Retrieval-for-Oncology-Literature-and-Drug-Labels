import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Minus, Send, Sparkles } from "lucide-react";
import { api, type RetrieveResponse } from "../api/client";
import { Badge, Button, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading, NotAvailable } from "../components/States";
import { formatMs, formatScore, methodLabel, tierLabel } from "../lib/format";

const METHODS = ["bm25", "vector", "hybrid", "hybrid_rerank"] as const;

const EXAMPLES = [
  "What are the symptoms of breast cancer?",
  "What is the Gleason score in prostate cancer?",
  "HER2-positive metastatic breast cancer treatment",
  "What eligibility criteria do trials list for glioblastoma?",
];

/**
 * The Compare page: one question, four retrieval methods, side by side.
 *
 * This is the project's core demonstration, and it is deliberately the
 * CHEAPEST page in the console: `/retrieve` never calls a language model, so
 * a reader can run this as many times as they like without touching the LLM
 * quota. That is why the comparison lives here rather than being a mode of
 * the Ask page.
 *
 * The table a reader should look at is `rank_movement`: the same chunk's rank
 * under each method, with a blank where a method did not return it at all.
 * Those blanks are the most informative cells on the page - they are where
 * the methods actually disagree.
 */
export default function ComparePage() {
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(10);

  const compare = useMutation({
    mutationFn: (text: string) =>
      api.postRetrieve({ question: text, method: "all", top_k: topK }),
  });

  function submit(text: string) {
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    setQuestion(trimmed);
    compare.mutate(trimmed);
  }

  return (
    <div className="space-y-5">
      <Card
        title="Compare retrieval methods"
        description="One question, four methods, no language model. This path costs nothing but local CPU, so it can be run freely."
      >
        <form
          onSubmit={(event) => {
            event.preventDefault();
            submit(question);
          }}
          className="space-y-3"
        >
          <label htmlFor="compare-question" className="sr-only">
            Question to compare
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="compare-question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              maxLength={2000}
              placeholder="e.g. HER2-positive metastatic breast cancer treatment"
              className="flex-1 rounded-md border border-border bg-bg px-3 py-2 text-sm"
            />
            <label className="flex items-center gap-2 text-sm">
              <span className="text-muted">Top-k</span>
              <select
                value={topK}
                onChange={(event) => setTopK(Number(event.target.value))}
                className="rounded-md border border-border bg-bg px-2 py-2 text-sm"
                aria-label="Results per method"
              >
                {[5, 10, 20].map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
            <Button type="submit" disabled={compare.isPending || question.trim().length < 3}>
              <Send className="h-4 w-4" aria-hidden="true" />
              Compare
            </Button>
          </div>
          <p className="text-xs text-muted">
            Top-k caps how many results are returned per method. It does not
            change the retrieval configuration, so the ranking shown is the
            ranking the pipeline produces.
          </p>
        </form>

        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => submit(example)}
              disabled={compare.isPending}
              className="rounded-full border border-border bg-surface-2 px-3 py-1 text-xs hover:bg-surface disabled:opacity-50"
            >
              {example}
            </button>
          ))}
        </div>
      </Card>

      {compare.isPending ? (
        <Card>
          <Loading label="Running four retrieval methods" />
        </Card>
      ) : null}
      {compare.isError ? (
        <ErrorState error={compare.error} onRetry={() => submit(question)} />
      ) : null}
      {compare.data ? <CompareResults response={compare.data.data} /> : null}
      {!compare.data && !compare.isPending && !compare.isError ? (
        <Empty
          title="No comparison yet"
          hint="Enter a question, or pick an example. Each method's ranked list and every chunk's rank movement across methods will appear here."
        />
      ) : null}
    </div>
  );
}

function CompareResults({ response }: { response: RetrieveResponse }) {
  const byMethod = new Map(response.methods.map((m) => [m.method, m]));

  return (
    <div className="space-y-5">
      <Card title="Per-method latency">
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {METHODS.map((method) => {
            const result = byMethod.get(method);
            return (
              <Stat
                key={method}
                label={methodLabel(method)}
                value={result ? formatMs(result.latency_ms) : <NotAvailable />}
                hint={result ? `${result.items.length} results` : undefined}
              />
            );
          })}
        </dl>
        <p className="mt-3 text-xs text-muted">
          BM25 scales with the corpus; the cross-encoder scales with the
          candidate pool, not the corpus. Dense search is a FAISS exact
          inner-product scan and is the cheapest stage.
        </p>
      </Card>

      <Card
        title="Rank movement across methods"
        description="One row per chunk returned by any method. A blank cell means that method did not return the chunk in its top-k at all — those are the cells where the methods disagree."
      >
        {(response.rank_movement ?? []).length === 0 ? (
          <Empty title="No results" />
        ) : (
          <Table
            caption="Rank of each chunk under each retrieval method"
            head={
              <tr>
                <Th>Document / section</Th>
                <Th>Tier</Th>
                {METHODS.map((method) => (
                  <Th key={method} numeric>
                    {methodLabel(method).replace(" only", "")}
                  </Th>
                ))}
                <Th>Movement</Th>
              </tr>
            }
          >
            {(response.rank_movement ?? []).map((row) => {
              const bm25 = row.ranks.bm25 ?? null;
              const reranked = row.ranks.hybrid_rerank ?? null;
              return (
                <tr key={row.chunk.chunk_id} className="hover:bg-surface-2">
                  <Td>
                    <div className="max-w-sm">
                      <p className="truncate font-medium">{row.chunk.title}</p>
                      <p className="truncate text-xs text-muted">{row.chunk.section}</p>
                    </div>
                  </Td>
                  <Td>
                    <Badge tone="neutral">{tierLabel(row.chunk.source_tier)}</Badge>
                  </Td>
                  {METHODS.map((method) => {
                    const rank = row.ranks[method] ?? null;
                    const isBest = row.best_method === method;
                    return (
                      <Td key={method} numeric>
                        {rank === null ? (
                          <span
                            className="text-muted"
                            title={`${methodLabel(method)} did not return this chunk in its top-k`}
                          >
                            —
                          </span>
                        ) : (
                          <span className={isBest ? "font-semibold text-accent" : undefined}>
                            {rank}
                          </span>
                        )}
                      </Td>
                    );
                  })}
                  <Td>
                    <MovementIndicator from={bm25} to={reranked} />
                  </Td>
                </tr>
              );
            })}
          </Table>
        )}
        <p className="mt-3 text-xs text-muted">
          The movement column compares BM25 to hybrid+rerank, which is the
          comparison the architecture exists to make. A chunk that BM25 never
          returned and the full pipeline ranks first is a chunk only the hybrid
          found.
        </p>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        {METHODS.map((method) => {
          const result = byMethod.get(method);
          if (!result) return null;
          return (
            <Card
              key={method}
              title={result.label}
              description={`${result.items.length} results · ${formatMs(result.latency_ms)}`}
            >
              {result.items.length === 0 ? (
                <Empty title="No results for this method" />
              ) : (
                <ol className="space-y-2">
                  {result.items.map((item) => (
                    <li
                      key={item.chunk.chunk_id}
                      className="rounded-md border border-border bg-surface-2 p-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium">
                            <span className="mr-1.5 text-muted">{item.rank}.</span>
                            {item.chunk.title}
                          </p>
                          <p className="truncate text-xs text-muted">
                            {item.chunk.section}
                          </p>
                        </div>
                        <span className="shrink-0 tabular-nums text-xs font-semibold">
                          {formatScore(item.score, 3)}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-2 text-[0.7rem] text-muted">
                        <span>{tierLabel(item.chunk.source_tier)}</span>
                        {Object.entries(item.stage_ranks ?? {}).map(([stage, rank]) => (
                          <span key={stage}>
                            {stage} #{rank}
                          </span>
                        ))}
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          );
        })}
      </div>

      <p className="text-xs text-muted">
        Request id <code className="font-mono">{response.request_id}</code> · index{" "}
        <code className="font-mono">{response.index_version}</code> · total{" "}
        {formatMs(response.timings_ms.total_ms)}
      </p>
    </div>
  );
}

function MovementIndicator({ from, to }: { from: number | null; to: number | null }) {
  if (from === null && to === null) {
    return <span className="text-muted">—</span>;
  }
  if (from === null) {
    return (
      <Badge tone="accent" title="BM25 did not return this chunk; the full pipeline did">
        <Sparkles className="h-3 w-3" aria-hidden="true" />
        hybrid only
      </Badge>
    );
  }
  if (to === null) {
    return (
      <Badge tone="warn" title="BM25 returned this chunk but the full pipeline did not">
        dropped by rerank
      </Badge>
    );
  }
  const delta = from - to;
  if (delta === 0) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-muted">
        <Minus className="h-3 w-3" aria-hidden="true" />
        unchanged
      </span>
    );
  }
  const improved = delta > 0;
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs ${improved ? "text-ok" : "text-warn"}`}
      title={`BM25 rank ${from} → hybrid+rerank rank ${to}`}
    >
      {improved ? (
        <ArrowUp className="h-3 w-3" aria-hidden="true" />
      ) : (
        <ArrowDown className="h-3 w-3" aria-hidden="true" />
      )}
      {Math.abs(delta)} place{Math.abs(delta) === 1 ? "" : "s"}
    </span>
  );
}
