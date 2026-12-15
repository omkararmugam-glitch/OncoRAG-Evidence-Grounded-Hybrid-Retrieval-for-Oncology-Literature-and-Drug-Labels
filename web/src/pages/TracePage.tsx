import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Send } from "lucide-react";
import { api, type QueryResponse } from "../api/client";
import { Badge, Button, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading, NotAvailable } from "../components/States";
import { formatMs, formatScore, tierLabel } from "../lib/format";
import { HelpButton } from "../reference/HelpPanel";

/**
 * The evidence trace: for one question, every chunk the pipeline considered,
 * with its rank in each retriever, its fused score, its cross-encoder score,
 * and whether it survived tier selection.
 *
 * This runs the FULL pipeline (`/query`) rather than `/retrieve`, because the
 * things it exists to show — the gate decision, tier selection, and which
 * tiers were dropped and why — only exist on that path. The cost is one LLM
 * call; the Compare page is the free one.
 */
export default function TracePage() {
  const [question, setQuestion] = useState("");

  const trace = useMutation({
    mutationFn: (text: string) =>
      api.postQuery({ question: text, bypass_cache: false, self_correct: false, mode: "classic" }),
  });

  function submit(text: string) {
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    setQuestion(trimmed);
    trace.mutate(trimmed);
  }

  return (
    <div className="space-y-5">
      <Card
        title="Evidence trace"
        description="Every stage score for every chunk the pipeline considered, plus the gate and tier-selection decisions."
      >
        <form
          onSubmit={(event) => {
            event.preventDefault();
            submit(question);
          }}
          className="flex flex-col gap-2 sm:flex-row"
        >
          <label htmlFor="trace-question" className="sr-only">
            Question to trace
          </label>
          <input
            id="trace-question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={2000}
            placeholder="e.g. What is the Gleason score in prostate cancer?"
            className="flex-1 rounded-md border border-border bg-bg px-3 py-2 text-sm"
          />
          <Button type="submit" disabled={trace.isPending || question.trim().length < 3}>
            <Send className="h-4 w-4" aria-hidden="true" />
            Trace
          </Button>
        </form>
        <p className="mt-2 text-xs text-muted">
          This runs the full pipeline, including a language-model call when one
          is available. For retrieval comparison without that cost, use the
          Compare page.
        </p>
      </Card>

      {trace.isPending ? (
        <Card>
          <Loading label="Running the pipeline and collecting the trace" />
        </Card>
      ) : null}
      {trace.isError ? (
        <ErrorState error={trace.error} onRetry={() => submit(question)} />
      ) : null}
      {trace.data ? <TraceView response={trace.data.data} /> : null}
      {!trace.data && !trace.isPending && !trace.isError ? (
        <Empty
          title="No trace yet"
          hint="Enter a question. You will see each chunk's dense rank, BM25 rank, fused score and cross-encoder score, and why each tier was kept or dropped."
        />
      ) : null}
    </div>
  );
}

function TraceView({ response }: { response: QueryResponse }) {
  const contextChunkIds = new Set(response.context_blocks.map((b) => b.chunk_id));
  const blockNumberByChunk = new Map(
    response.context_blocks.map((b) => [b.chunk_id, b.number]),
  );

  return (
    <div className="space-y-5">
      <Card title="Gate and routing decisions">
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Stat
            label="Gate outcome"
            value={
              response.refusal.by === "gate"
                ? "refused"
                : response.refusal.by === "llm"
                  ? "admitted, model declined"
                  : "admitted"
            }
          />
          <Stat
            label="Top rerank score"
            value={
              response.refusal.gate_score === null ? (
                <NotAvailable hint="Reranking disabled" />
              ) : (
                formatScore(response.refusal.gate_score)
              )
            }
            hint={`floor ${formatScore(response.refusal.pool_floor)}`}
          />
          <Stat label="Routing" value={response.decomposition?.method ?? "single"} />
          <Stat label="Pool size" value={response.retrieved.length} />
        </dl>

        {(response.rejected_tiers ?? []).length ? (
          <div className="mt-4">
            <p className="text-xs font-medium uppercase tracking-wide text-muted">
              Tiers dropped by the per-tier gate
            </p>
            <Table
              className="mt-2"
              caption="Tiers dropped and the scores that dropped them"
              head={
                <tr>
                  <Th>Tier</Th>
                  <Th numeric>Best score</Th>
                  <Th numeric>Threshold</Th>
                  <Th>Why</Th>
                </tr>
              }
            >
              {(response.rejected_tiers ?? []).map((tier) => (
                <tr key={tier.tier}>
                  <Td>{tierLabel(tier.tier)}</Td>
                  <Td numeric>{formatScore(tier.best_score)}</Td>
                  <Td numeric>{formatScore(tier.threshold)}</Td>
                  <Td className="text-muted">
                    best passage did not clear the per-tier threshold, so the
                    tier earned no heading
                  </Td>
                </tr>
              ))}
            </Table>
          </div>
        ) : null}

        {(response.sub_retrievals ?? []).length ? (
          <div className="mt-4">
            <p className="text-xs font-medium uppercase tracking-wide text-muted">
              Per-factor retrieval passes
            </p>
            <Table
              className="mt-2"
              caption="Each decomposed factor's own retrieval and gate outcome"
              head={
                <tr>
                  <Th>Factor</Th>
                  <Th>Query sent</Th>
                  <Th numeric>Top score</Th>
                  <Th numeric>Kept</Th>
                  <Th>Gate</Th>
                </tr>
              }
            >
              {(response.sub_retrievals ?? []).map((sub) => (
                <tr key={`${sub.label}-${sub.query}`}>
                  <Td className="font-medium">{sub.label}</Td>
                  <Td className="text-muted">{sub.query}</Td>
                  <Td numeric>{formatScore(sub.top_score)}</Td>
                  <Td numeric>{sub.kept}</Td>
                  <Td>
                    {sub.gated_out ? (
                      <Badge tone="warn">dropped</Badge>
                    ) : (
                      <Badge tone="ok">kept</Badge>
                    )}
                  </Td>
                </tr>
              ))}
            </Table>
          </div>
        ) : null}
      </Card>

      <Card
        title="Per-chunk stage scores"
        description="The reranked candidate pool, best first. Rank columns are each retriever's own ranking; a blank means that retriever did not return the chunk."
      >
        <Table
          caption="Stage-by-stage scores for every chunk in the pool"
          head={
            <tr>
              <Th numeric>#</Th>
              <Th>Document / section</Th>
              <Th>Tier</Th>
              <Th numeric>
                Dense rank
                <HelpButton term="dense-retrieval" label="dense rank" />
              </Th>
              <Th numeric>
                BM25 rank
                <HelpButton term="bm25" label="BM25 rank" />
              </Th>
              <Th numeric>Vector score</Th>
              <Th numeric>BM25 score</Th>
              <Th numeric>
                RRF
                <HelpButton term="rrf" label="the RRF score" />
              </Th>
              <Th numeric>
                Rerank
                <HelpButton term="reranker" label="the rerank score" />
              </Th>
              <Th>In prompt</Th>
            </tr>
          }
        >
          {response.retrieved.map((item) => {
            const inPrompt = contextChunkIds.has(item.chunk.chunk_id);
            const blockNumber = blockNumberByChunk.get(item.chunk.chunk_id);
            return (
              <tr
                key={item.chunk.chunk_id}
                className={inPrompt ? "bg-accent/5 hover:bg-accent/10" : "hover:bg-surface-2"}
              >
                <Td numeric>{item.rank}</Td>
                <Td>
                  <div className="max-w-xs">
                    <p className="truncate font-medium">{item.chunk.title}</p>
                    <p className="truncate text-xs text-muted">{item.chunk.section}</p>
                  </div>
                </Td>
                <Td>
                  <Badge tone="neutral">{tierLabel(item.chunk.source_tier)}</Badge>
                </Td>
                <Td numeric>{item.stage_ranks?.vector ?? "—"}</Td>
                <Td numeric>{item.stage_ranks?.bm25 ?? "—"}</Td>
                <Td numeric>
                  {item.scores.vector_score === null ? "—" : formatScore(item.scores.vector_score, 3)}
                </Td>
                <Td numeric>
                  {item.scores.bm25_score == null ? "—" : item.scores.bm25_score.toFixed(2)}
                </Td>
                <Td numeric>
                  {item.scores.rrf_score == null ? "—" : item.scores.rrf_score.toFixed(4)}
                </Td>
                <Td numeric className="font-semibold">
                  {item.scores.rerank_score === null ? "—" : formatScore(item.scores.rerank_score)}
                </Td>
                <Td>
                  {inPrompt ? (
                    <Badge tone="accent">[{blockNumber}]</Badge>
                  ) : (
                    <span className="text-xs text-muted">no</span>
                  )}
                </Td>
              </tr>
            );
          })}
        </Table>
        <div className="mt-3 space-y-1 text-xs text-muted">
          <p>
            A chunk can be found by one retriever and not the other — that
            disagreement is what Reciprocal Rank Fusion exists to combine.
          </p>
          <p>
            Rows highlighted and marked with a bracketed number are the ones
            that reached the prompt; the rest were retrieved but did not
            survive tier selection or the context budget.
          </p>
        </div>
      </Card>

      <Card title="Latency by stage">
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {Object.entries(response.timings_ms)
            .filter(([key]) => key.endsWith("_ms"))
            .map(([key, value]) => (
              <Stat
                key={key}
                label={key.replace(/_ms$/, "").replace(/_/g, " ")}
                value={formatMs(value)}
              />
            ))}
        </dl>
      </Card>
    </div>
  );
}
