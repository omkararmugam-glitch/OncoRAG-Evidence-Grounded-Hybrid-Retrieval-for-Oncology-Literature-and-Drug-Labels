import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  BadgeCheck,
  CircleSlash,
  Clock,
  Database,
  FileText,
  Info,
  Send,
  ShieldAlert,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { api, type QueryResponse } from "../api/client";
import { AnswerSections } from "../explain/AnswerSections";
import { Badge, Button, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { ErrorState, Loading, NotAvailable } from "../components/States";
import { PrivacyFirstUseNotice } from "../components/SafetyNotice";
import {
  CorrectionsPanel,
  FactorCoverageNotice,
  VerificationBadge,
} from "../components/Verification";
import { formatMs, formatScore, tierLabel } from "../lib/format";
import { SelfCorrectToggle } from "../components/SelfCorrectToggle";
import {
  LocalModelWarning,
  useLocalModelAllowed,
  UnverifiedDraftWarning,
  unverifiedDraft,
} from "../components/ModelWarnings";
import { ModeSelect, ModeTracePanel, ProviderSelect, type ProviderChoice, type RagMode } from "../components/ModeTrace";
import { HelpButton } from "../reference/HelpPanel";

/**
 * Example questions.
 *
 * Chosen to show the system's real behaviours rather than only its best: one
 * per tier, one multi-factor question that triggers factor decomposition, and
 * one whose subject is absent so a reader can see a refusal. Phrased as
 * questions about documentation, never as "what should I take" - invariant 4.
 */
const EXAMPLES = [
  "What are the symptoms of breast cancer?",
  "How is colon cancer staged under the AJCC TNM system?",
  "What does the label state about the contraindications of trastuzumab?",
  "Stage II HER2-positive breast cancer with no prior chemotherapy — what does the documentation say about treatment approaches?",
  "What eligibility criteria do registered trials list for metastatic pancreatic cancer?",
  "How is iron deficiency anaemia distinguished from thalassaemia trait?",
];

export default function AskPage() {
  const [question, setQuestion] = useState("");
  const [openBlock, setOpenBlock] = useState<number | null>(null);
  const [feedbackSent, setFeedbackSent] = useState(false);
  // Off at every visit: a reader opts in per question set, and the choice is never stored.
  const [selfCorrect, setSelfCorrect] = useState(false);
  const [mode, setMode] = useState<RagMode>("classic");
  const [provider, setProvider] = useState<ProviderChoice>("");
  const localAllowed = useLocalModelAllowed();

  const ask = useMutation({
    mutationFn: (text: string) =>
      api.postQuery({
        question: text,
        bypass_cache: false,
        mode,
        self_correct: mode === "classic" && selfCorrect,
        ...(provider ? { provider } : {}),
      }),
    onMutate: () => {
      setOpenBlock(null);
      setFeedbackSent(false);
    },
  });

  const feedback = useMutation({
    mutationFn: (body: { rating: number; category: string }) =>
      api.postFeedback({
        request_id: ask.data!.data.request_id,
        rating: body.rating,
        category: body.category as never,
      }),
    onSuccess: () => setFeedbackSent(true),
  });

  const response = ask.data?.data;
  const cacheStatus = ask.data?.cacheStatus;

  function submit(text: string) {
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    setQuestion(trimmed);
    ask.mutate(trimmed);
  }

  return (
    <div className="space-y-5">
      <PrivacyFirstUseNotice />

      <Card
        title="Ask a question"
        description="Answers report what the retrieved documents state. Text is shown exactly as generated, including citations and closing notices."
      >
        <form
          onSubmit={(event) => {
            event.preventDefault();
            submit(question);
          }}
          className="space-y-3"
        >
          <label htmlFor="question" className="sr-only">
            Your question
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              maxLength={2000}
              placeholder="e.g. How is colon cancer staged under the AJCC TNM system?"
              className="flex-1 rounded-md border border-border bg-bg px-3 py-2 text-sm"
              aria-describedby="question-help"
            />
            <Button type="submit" disabled={ask.isPending || question.trim().length < 3}>
              <Send className="h-4 w-4" aria-hidden="true" />
              Ask
            </Button>
          </div>
          <ModeSelect value={mode} onChange={setMode} disabled={ask.isPending} />
          <ProviderSelect value={provider} onChange={setProvider} disabled={ask.isPending} allowLocal={localAllowed} />
          <LocalModelWarning selected={provider === "ollama"} />
          <SelfCorrectToggle
            checked={selfCorrect}
            onChange={setSelfCorrect}
            disabled={ask.isPending || mode !== "classic"}
          />
          <p id="question-help" className="text-xs text-muted">
            Do not enter personal health information. {question.length}/2000
            characters.
          </p>
        </form>

        <div className="mt-4">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted">
            Example questions
          </p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => submit(example)}
                disabled={ask.isPending}
                className="rounded-full border border-border bg-surface-2 px-3 py-1 text-left text-xs hover:bg-surface disabled:opacity-50"
              >
                {example.length > 72 ? `${example.slice(0, 72)}…` : example}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {ask.isPending ? (
        <Card>
          <Loading label="Retrieving passages and generating an answer" />
        </Card>
      ) : null}

      {ask.isError ? (
        <ErrorState error={ask.error} onRetry={() => submit(question)} />
      ) : null}

      {response ? (
        <AnswerView
          response={response}
          cacheStatus={cacheStatus ?? null}
          openBlock={openBlock}
          onOpenBlock={setOpenBlock}
          onFeedback={(rating, category) => feedback.mutate({ rating, category })}
          feedbackSent={feedbackSent}
          feedbackPending={feedback.isPending}
        />
      ) : null}
    </div>
  );
}

function AnswerView({
  response,
  cacheStatus,
  openBlock,
  onOpenBlock,
  onFeedback,
  feedbackSent,
  feedbackPending,
}: {
  response: QueryResponse;
  cacheStatus: "HIT" | "MISS" | null;
  openBlock: number | null;
  onOpenBlock: (n: number | null) => void;
  onFeedback: (rating: number, category: string) => void;
  feedbackSent: boolean;
  feedbackPending: boolean;
}) {
  const block = response.context_blocks.find((b) => b.number === openBlock);

  return (
    <div className="space-y-5">
      {/*
        Retrieval-only notice. Invariant 6: this is a MODE, not an error, so it
        is an informational panel above working results - not an error state,
        and not a blank page.
      */}
      {response.mode === "retrieval_only" && response.generation_unavailable ? (
        <div
          role="note"
          className="rounded-lg border border-warn/40 bg-warn/15 p-4 text-sm"
        >
          <div className="flex items-start gap-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
            <div>
              <p className="font-semibold">Generation unavailable</p>
              <p className="mt-1 text-muted">
                {response.generation_unavailable.detail} The retrieved passages
                are listed below and are unaffected.
              </p>
              <p className="mt-1 text-xs text-muted">
                Reason code:{" "}
                <code className="font-mono">
                  {response.generation_unavailable.reason}
                </code>
              </p>
            </div>
          </div>
        </div>
      ) : null}

      {/* Refusal state: which layer refused is shown, because the two mean
          different things and the project reports them separately. */}
      {response.refusal.refused ? (
        <div
          role="note"
          className="rounded-lg border border-border bg-surface-2 p-4 text-sm"
        >
          <div className="flex items-start gap-2">
            <CircleSlash className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
            <div>
              <p className="font-semibold">
                The system declined to answer —{" "}
                {response.refusal.by === "gate"
                  ? "refused in code by the relevance gate"
                  : "the model reported insufficient documentation"}
                {/* Which LAYER refused is the thing most worth explaining
                    here: the two measure different things and are reported
                    separately everywhere in this project. */}
                <HelpButton
                  term={
                    response.refusal.by === "gate"
                      ? "gate-only-refusal"
                      : "end-to-end-refusal"
                  }
                  label={
                    response.refusal.by === "gate"
                      ? "a gate refusal"
                      : "a refusal by the model"
                  }
                />
              </p>
              {response.refusal.reason ? (
                <p className="mt-1 text-muted">{response.refusal.reason}</p>
              ) : null}
              <dl className="mt-2 flex flex-wrap gap-4 text-xs text-muted">
                <div>
                  <dt className="inline font-medium">Refused by: </dt>
                  <dd className="inline">
                    <code className="font-mono">{response.refusal.by}</code>
                  </dd>
                </div>
                <div>
                  <dt className="inline font-medium">Gate score: </dt>
                  <dd className="inline">
                    {response.refusal.gate_score === null ? (
                      <NotAvailable hint="Reranking was disabled, so there is no cross-encoder score to gate on" />
                    ) : (
                      formatScore(response.refusal.gate_score)
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="inline font-medium">Pool floor: </dt>
                  <dd className="inline">{formatScore(response.refusal.pool_floor)}</dd>
                </div>
              </dl>
            </div>
          </div>
        </div>
      ) : null}

      <Card
        title="Answer"
        description={
          response.mode === "full"
            ? "Generated text, shown exactly as produced."
            : "No generated prose for this request."
        }
        actions={
          <div className="flex flex-wrap items-center gap-1.5">
            {unverifiedDraft(response) ? (
              <Badge tone="danger">Unverified draft</Badge>
            ) : (
              <VerificationBadge verification={response.verification} />
            )}
            {cacheStatus ? (
              <Badge
                tone={cacheStatus === "HIT" ? "accent" : "neutral"}
                title={
                  cacheStatus === "HIT"
                    ? "Served from cache. Generated earlier - see the timestamp below."
                    : "Generated for this request."
                }
              >
                cache {cacheStatus.toLowerCase()}
              </Badge>
            ) : null}
            <Badge tone="neutral" className="font-mono" title="Model that produced this answer">
              {response.model}
            </Badge>
          </div>
        }
      >
        <UnverifiedDraftWarning response={response} />
        {response.provider === "ollama" ? <LocalModelWarning selected /> : null}
        <FactorCoverageNotice coverage={response.factor_coverage} />

        {response.answer_markdown.trim() ? (
          <AnswerSections
            markdown={response.answer_display_markdown ?? response.answer_markdown}
            question={response.question}
            blocks={response.context_blocks}
            onCitationClick={(n) => onOpenBlock(n === openBlock ? null : n)}
          />
        ) : (
          <p className="text-sm text-muted">
            No generated text for this request. The retrieved passages are below.
          </p>
        )}

        {/* What the correction loop changed, with the before and after text.
            Below the answer, collapsed: the repaired text is what the reader
            came for, and the record is there to be checked, not read first. */}
        {response.verification ? (
          <div className="mt-5">
            <CorrectionsPanel verification={response.verification} />
          </div>
        ) : null}

        {/* Which tiers earned a section, and which were dropped and why. */}
        {(response.sections_included ?? []).length ||
        (response.rejected_tiers ?? []).length ? (
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {(response.sections_included ?? []).length ? (
              <div className="rounded-md border border-border bg-surface-2 p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-muted">
                  Sections included
                </p>
                <ul className="mt-2 space-y-1 text-sm">
                  {(response.sections_included ?? []).map((section) => (
                    <li key={section.tier} className="flex items-baseline justify-between gap-2">
                      <span>
                        {response.heading_labels?.[section.heading] ?? section.heading}
                        <HelpButton term="tier-heading" label="a tier heading" />
                      </span>
                      <span className="tabular-nums text-xs text-muted">
                        {formatScore(section.best_score)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {(response.rejected_tiers ?? []).length ? (
              <div className="rounded-md border border-border bg-surface-2 p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-muted">
                  Tiers dropped
                </p>
                <ul className="mt-2 space-y-1 text-sm">
                  {(response.rejected_tiers ?? []).map((tier) => (
                    <li key={tier.tier} className="flex items-baseline justify-between gap-2">
                      <span>{tierLabel(tier.tier)}</span>
                      <span className="tabular-nums text-xs text-muted">
                        {formatScore(tier.best_score)} &lt; {formatScore(tier.threshold)}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-muted">
                  A tier earns a heading only if its best passage clears the
                  per-tier threshold. A heading is a promise that something
                  worth reading sits under it.
                </p>
              </div>
            ) : null}
          </div>
        ) : null}
      </Card>

      {/* The cited source, opened from a citation chip. */}
      {block ? (
        <Card
          title={`Source [${block.number}] — ${block.title}`}
          description={block.section}
          actions={
            <div className="flex items-center gap-2">
              <Badge tone="neutral">{tierLabel(block.source_tier)}</Badge>
              <Button variant="ghost" onClick={() => onOpenBlock(null)}>
                Close
              </Button>
            </div>
          }
        >
          <p className="whitespace-pre-wrap text-sm leading-relaxed">{block.text}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted">
            <span>
              Rerank score <strong className="tabular-nums">{formatScore(block.score)}</strong>
            </span>
            <code className="font-mono">{block.chunk_id}</code>
            {block.source_url ? (
              <a
                href={block.source_url}
                target="_blank"
                rel="noreferrer noopener"
                className="text-accent underline"
              >
                Open the original source
              </a>
            ) : (
              <NotAvailable hint="No source URL recorded for this chunk" />
            )}
          </div>
        </Card>
      ) : null}

      <ModeTracePanel mode={response.rag_mode} trace={response.mode_trace} />

      <div className="grid gap-5 lg:grid-cols-2">
        <CitationPanel response={response} onOpenBlock={onOpenBlock} />
        <TimingPanel response={response} />
      </div>

      <Card
        title="Context sent to the model"
        description={`${response.context_blocks.length} numbered blocks, in prompt order. These are the passages the answer could draw on.`}
      >
        {response.context_blocks.length === 0 ? (
          <p className="text-sm text-muted">No blocks reached the prompt.</p>
        ) : (
          <Table
            caption="Numbered context blocks"
            head={
              <tr>
                <Th>#</Th>
                <Th>Document</Th>
                <Th>Section</Th>
                <Th>Tier</Th>
                <Th numeric>Score</Th>
              </tr>
            }
          >
            {response.context_blocks.map((contextBlock) => (
              <tr key={contextBlock.number} className="hover:bg-surface-2">
                <Td>
                  <button
                    type="button"
                    onClick={() => onOpenBlock(contextBlock.number)}
                    className="font-mono text-accent underline"
                  >
                    [{contextBlock.number}]
                  </button>
                </Td>
                <Td className="max-w-xs truncate" >{contextBlock.title}</Td>
                <Td className="max-w-xs truncate text-muted">{contextBlock.section}</Td>
                <Td>
                  <Badge tone="neutral">{tierLabel(contextBlock.source_tier)}</Badge>
                </Td>
                <Td numeric>{formatScore(contextBlock.score)}</Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {response.mode === "full" && !response.refusal.refused ? (
        <Card
          title="Was this answer useful?"
          description="Feedback is stored against the request id, not the question text."
        >
          {feedbackSent ? (
            <p className="text-sm text-ok">Thank you — feedback recorded.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                disabled={feedbackPending}
                onClick={() => onFeedback(5, "helpful")}
              >
                <ThumbsUp className="h-4 w-4" aria-hidden="true" />
                Useful
              </Button>
              <Button
                variant="secondary"
                disabled={feedbackPending}
                onClick={() => onFeedback(2, "not_relevant")}
              >
                <ThumbsDown className="h-4 w-4" aria-hidden="true" />
                Not relevant
              </Button>
              <Button
                variant="secondary"
                disabled={feedbackPending}
                onClick={() => onFeedback(1, "unsafe_phrasing")}
              >
                <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                Phrasing concern
              </Button>
              <Button
                variant="secondary"
                disabled={feedbackPending}
                onClick={() => onFeedback(2, "wrong_citation")}
              >
                <FileText className="h-4 w-4" aria-hidden="true" />
                Citation looks wrong
              </Button>
            </div>
          )}
        </Card>
      ) : null}

      <p className="text-xs text-muted">
        Request id <code className="font-mono">{response.request_id}</code> · index{" "}
        <code className="font-mono">{response.index_version}</code> · prompt{" "}
        <code className="font-mono">{response.prompt_version}</code>
        {response.cached ? " · served from cache" : null}
      </p>
    </div>
  );
}

function CitationPanel({
  response,
  onOpenBlock,
}: {
  response: QueryResponse;
  onOpenBlock: (n: number) => void;
}) {
  const citations = response.citations;
  return (
    <Card
      title="Citation verification"
      description="Checked after generation: every bracketed number is matched against the blocks that were actually in the prompt."
    >
      {!citations ? (
        <p className="text-sm">
          <NotAvailable hint="No citation report was produced - there was no generated answer to check" />
        </p>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {citations.is_clean ? (
              <Badge tone="ok">
                <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" />
                all citations verified
              </Badge>
            ) : (
              <Badge tone="danger">
                {citations.invalid_numbers.length} invalid citation
                {citations.invalid_numbers.length === 1 ? "" : "s"}
              </Badge>
            )}
            {!citations.has_any_citation ? (
              <Badge tone="warn">no citations in the answer</Badge>
            ) : null}
          </div>

          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-muted">
              Verified ({citations.verified.length})
            </p>
            <div className="mt-1 flex flex-wrap gap-1">
              {citations.verified.length === 0 ? (
                <span className="text-sm text-muted">none</span>
              ) : (
                citations.verified.map((number) => (
                  <button
                    key={number}
                    type="button"
                    onClick={() => onOpenBlock(number)}
                    className="rounded border border-ok/40 bg-ok/10 px-1.5 text-xs font-mono text-ok"
                  >
                    [{number}]
                  </button>
                ))
              )}
            </div>
          </div>

          {citations.invalid_numbers.length ? (
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-danger">
                Invalid — cited but not in the prompt
              </p>
              <div className="mt-1 flex flex-wrap gap-1">
                {citations.invalid_numbers.map((number) => (
                  <span
                    key={number}
                    className="rounded border border-danger/40 bg-danger/10 px-1.5 text-xs font-mono text-danger"
                  >
                    [{number}]
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-muted">
              In the prompt but not cited ({citations.uncited_block_numbers.length})
            </p>
            <p className="mt-1 text-xs text-muted">
              Not a fault: a block can be retrieved and legitimately unused.
            </p>
          </div>

          <div className="border-t border-border pt-3">
            <p className="text-xs font-medium uppercase tracking-wide text-muted">
              Closing notices
            </p>
            <p className="mt-1 text-sm">
              {response.disclaimers.model_complied ? (
                <Badge tone="ok">model included all required notices</Badge>
              ) : (
                <Badge
                  tone="warn"
                  title="The pipeline appended these because the model omitted them. Shown rather than hidden, because it is the measurement of prompt compliance."
                >
                  {response.disclaimers.added_by_code.length} appended by code
                </Badge>
              )}
            </p>
            {response.disclaimers.required.length === 0 ? (
              <p className="mt-2 text-xs text-muted">
                No closing notice was required for the tiers cited.
              </p>
            ) : (
              <ul className="mt-2 space-y-1 text-xs text-muted">
                {response.disclaimers.required.map((line) => (
                  <li key={line}>• {line}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

function TimingPanel({ response }: { response: QueryResponse }) {
  const timings = response.timings_ms;
  const order = [
    ["decomposition_ms", "Question routing"],
    ["dense_ms", "Dense (embed + FAISS)"],
    ["bm25_ms", "BM25"],
    ["rrf_ms", "Fusion (RRF)"],
    ["rerank_ms", "Cross-encoder rerank"],
    ["retrieval_ms", "Retrieval total"],
    ["generation_ms", "Generation"],
    ["total_ms", "Total"],
  ] as const;

  return (
    <Card
      title="Latency breakdown"
      description="Measured per stage for this request."
      actions={
        <div className="flex items-center gap-1.5">
          <Clock className="h-4 w-4 text-muted" aria-hidden="true" />
          <span className="text-sm font-semibold tabular-nums">
            {formatMs(timings.total_ms)}
          </span>
        </div>
      }
    >
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {order.map(([key, label]) =>
          key in timings ? (
            <Stat key={key} label={label} value={formatMs(timings[key])} />
          ) : null,
        )}
      </dl>
      {response.decomposition ? (
        <div className="mt-4 border-t border-border pt-3 text-sm">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">
            Question routing
          </p>
          <p className="mt-1">
            Mode <code className="font-mono">{response.decomposition.method}</code>
            {(response.decomposition.factors ?? []).length
              ? ` · factors: ${(response.decomposition.factors ?? []).join(", ")}`
              : null}
          </p>
          {(response.sub_retrievals ?? []).length ? (
            <Table
              className="mt-2"
              caption="Per-factor retrieval"
              head={
                <tr>
                  <Th>Factor</Th>
                  <Th numeric>Top score</Th>
                  <Th numeric>Kept</Th>
                  <Th>Gate</Th>
                </tr>
              }
            >
              {(response.sub_retrievals ?? []).map((sub) => (
                <tr key={sub.label}>
                  <Td>{sub.label}</Td>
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
          ) : null}
        </div>
      ) : null}
      <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
        <Database className="h-3.5 w-3.5" aria-hidden="true" />
        {response.retrieved.length} passages in the reranked pool
      </p>
    </Card>
  );
}
