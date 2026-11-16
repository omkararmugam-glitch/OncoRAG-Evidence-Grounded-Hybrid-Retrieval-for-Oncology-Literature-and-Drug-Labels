import { useState } from "react";
import { ExternalLink } from "lucide-react";
import type { ExplainPassage, ExplainResponse } from "../api/client";
import { ErrorState, Loading } from "../components/States";
import { COPY } from "./copy";
import { readingLabel } from "./readingTime";

/** A passage, verbatim, with its tier label, link and licence. */
function PassageCard({ passage }: { passage: ExplainPassage }) {
  const [open, setOpen] = useState(false);
  const detailsId = `passage-${passage.chunk_id.replace(/[^a-zA-Z0-9]/g, "-")}`;
  return (
    <article
      className="rounded-md border border-border bg-surface p-3"
      aria-label={`Passage ${passage.number}: ${passage.title}`}
    >
      <header className="flex flex-wrap items-center gap-2 text-xs">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={detailsId}
          onClick={() => setOpen(!open)}
          title={open ? COPY.passageDetailsClose : COPY.passageDetailsOpen}
          className="rounded border border-accent/40 bg-accent/10 px-1.5 py-0.5 font-medium text-accent hover:bg-accent/20"
        >
          [{passage.number}] {passage.tier}
        </button>
        <span className="font-medium">{passage.title}</span>
        <span className="text-muted">— {passage.section}</span>
      </header>

      {/* Verbatim: no trimming, no re-wording. pre-wrap keeps the stored
          line breaks; nothing here edits the text. */}
      <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{passage.text}</p>

      <footer className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        {passage.url ? (
          <a
            href={passage.url}
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-1 text-accent underline-offset-2 hover:underline"
          >
            {COPY.sourceLink}
            <ExternalLink className="h-3 w-3" aria-hidden="true" />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        ) : (
          <span>{COPY.sourceLinkMissing}</span>
        )}
        <span>{passage.license ? `${COPY.licenseLabel}: ${passage.license}` : COPY.licenseMissing}</span>
        {readingLabel(passage.reading_seconds) ? <span>{readingLabel(passage.reading_seconds)}</span> : null}
      </footer>

      {open ? (
        <dl id={detailsId} className="mt-2 grid gap-1 rounded bg-surface-2 p-2 text-xs">
          <div>
            <dt className="inline font-medium">Document: </dt>
            <dd className="inline">{passage.title}</dd>
          </div>
          <div>
            <dt className="inline font-medium">Section: </dt>
            <dd className="inline">{passage.section}</dd>
          </div>
          <div>
            <dt className="inline font-medium">Passage id: </dt>
            <dd className="inline break-all font-mono">{passage.chunk_id}</dd>
          </div>
        </dl>
      ) : null}
    </article>
  );
}

/**
 * Everything an expansion shows: the optional summary, the passages, the
 * withheld note, and the empty / retrieval-only states. It renders only what
 * the API returned and never fills a missing field with a default.
 */
export function ExplainView({
  data,
  isLoading,
  error,
  onRetry,
  summaryOn,
  onSummaryChange,
  summaryLoading,
  depthHeading,
}: {
  data: ExplainResponse | undefined;
  isLoading: boolean;
  error: unknown;
  onRetry: () => void;
  summaryOn: boolean;
  onSummaryChange: (on: boolean) => void;
  summaryLoading: boolean;
  depthHeading: string;
}) {
  if (isLoading) return <Loading label={COPY.loading} />;
  if (error) {
    return (
      <div className="space-y-2">
        <ErrorState error={error} onRetry={onRetry} />
        <p className="text-xs text-muted">{COPY.extendedNote}</p>
      </div>
    );
  }
  if (!data) return null;

  const retrievalOnly = data.mode === "retrieval_only";
  const withheld = data.withheld_passages ?? [];

  return (
    <section aria-label={depthHeading} className="space-y-3">
      <div>
        <h4 className="text-sm font-semibold">{depthHeading}</h4>
        <p className="text-xs text-muted">
          {COPY.extendedNote} {COPY.passagesVerbatim}
        </p>
      </div>

      {retrievalOnly ? (
        <p role="note" className="rounded-md border border-warn/40 bg-warn/10 p-2 text-xs">
          {COPY.retrievalOnlyNotice}
        </p>
      ) : null}

      {data.no_more_detail ? (
        <div role="status" className="rounded-md border border-border bg-surface-2 p-3 text-sm">
          <p className="font-medium">{COPY.noMoreDetail}</p>
          {data.passages.length ? <p className="mt-1 text-muted">{COPY.closestPassages}</p> : null}
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
            <input
              type="checkbox"
              role="switch"
              checked={summaryOn}
              disabled={retrievalOnly}
              onChange={(event) => onSummaryChange(event.target.checked)}
              className="h-4 w-4"
            />
            <span>{COPY.summaryToggle}</span>
          </label>
          <span className="text-xs text-muted">
            {retrievalOnly ? COPY.summaryRetrievalOnly : COPY.summaryHint}
          </span>
        </div>
      )}

      {summaryOn && summaryLoading ? <Loading label={COPY.summaryLoading} className="p-2" /> : null}

      {summaryOn && !summaryLoading && data.summary ? (
        <div className="rounded-md border border-accent/40 bg-accent/5 p-3" aria-label={COPY.summaryHeading}>
          <p className="text-xs font-medium uppercase tracking-wide text-muted">{COPY.summaryHeading}</p>
          <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed">{data.summary}</p>
        </div>
      ) : null}
      {summaryOn && !summaryLoading && !data.summary && data.summary_message ? (
        <p role="status" className="rounded-md border border-border bg-surface-2 p-2 text-sm">
          {data.summary_status === "failed"
            ? COPY.summaryUnverified
            : data.summary_status === "budget_exhausted"
              ? COPY.summaryBudget
              : COPY.summaryUnavailable}
        </p>
      ) : null}

      <div className="space-y-2">
        {data.passages.map((passage) => (
          <PassageCard key={passage.chunk_id} passage={passage} />
        ))}
      </div>

      {withheld.length ? (
        <details className="rounded-md border border-border bg-surface-2 p-2 text-sm">
          <summary className="cursor-pointer font-medium">
            {COPY.withheldTitle} ({withheld.length})
          </summary>
          <p className="mt-1 text-xs text-muted">{COPY.withheldIntro}</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs">
            {withheld.map((item) => (
              <li key={item.chunk_id}>
                {item.title} — {item.section}: {item.reason}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}
