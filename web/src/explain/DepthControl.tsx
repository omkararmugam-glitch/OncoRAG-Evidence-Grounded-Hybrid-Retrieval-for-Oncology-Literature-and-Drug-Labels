import { useEffect, useId, useState } from "react";
import type { ExplainRequest } from "../api/client";
import { COPY, DEPTH_LABELS, type DepthKey } from "./copy";
import { ExplainView } from "./ExplainView";
import { readingLabel, readingSeconds } from "./readingTime";
import { useExplain } from "./useExplain";

export type Subject =
  | {
      kind: "section";
      sectionId: string;
      sectionText: string;
      question: string;
      excludeChunkIds: string[];
      sectionChunkIds?: string[];
    }
  | { kind: "term"; term: string; question?: string };

/** The control itself: three radios, each with its reading time beneath. */
export function DepthRadios({
  name,
  legend,
  value,
  onChange,
  smallSeconds,
  loadedSeconds,
}: {
  name: string;
  legend: string;
  value: DepthKey;
  onChange: (depth: DepthKey) => void;
  smallSeconds: number | null;
  loadedSeconds: Partial<Record<DepthKey, number | undefined>>;
}) {
  const options: DepthKey[] = ["small", "medium", "large"];
  return (
    <fieldset className="min-w-0">
      <legend className="sr-only">{legend}</legend>
      <div className="inline-flex flex-wrap gap-2">
        {options.map((option) => {
          const id = `${name}-${option}`;
          const seconds = option === "small" ? smallSeconds : loadedSeconds[option];
          const label =
            option === "small"
              ? (readingLabel(seconds) ?? COPY.readingNotAvailable)
              : seconds !== undefined
                ? (readingLabel(seconds) ?? COPY.readingNotAvailable)
                : COPY.readingNotLoaded;
          return (
            <div key={option}>
              <input
                id={id}
                type="radio"
                name={name}
                value={option}
                checked={value === option}
                onChange={() => onChange(option)}
                className="peer sr-only"
              />
              <label
                htmlFor={id}
                className="block min-w-[7rem] cursor-pointer rounded-md border border-border bg-surface px-3 py-1.5 text-center text-sm font-medium hover:bg-surface-2 peer-checked:border-accent peer-checked:bg-accent peer-checked:text-accent-fg peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent"
              >
                {DEPTH_LABELS[option]}
                <span className="block text-[0.7rem] font-normal">{label}</span>
              </label>
            </div>
          );
        })}
      </div>
    </fieldset>
  );
}

function requestFor(subject: Subject, depth: "medium" | "large", summary: boolean): ExplainRequest {
  if (subject.kind === "term") {
    return { term: subject.term, question: subject.question, depth, summary, exclude_chunk_ids: [] };
  }
  return {
    section_id: subject.sectionId,
    // The API caps section_text; the cap is a limit on the QUERY text only,
    // the section on the page is never trimmed.
    section_text: subject.sectionText.slice(0, 7900),
    question: subject.question,
    depth,
    summary,
    exclude_chunk_ids: subject.excludeChunkIds,
    section_chunk_ids: subject.sectionChunkIds ?? [],
  };
}

/**
 * Small | Medium | Large for one section of an answer.
 *
 * Small is the answer already on the page, so choosing it shows nothing new
 * and calls nothing. Medium and Large are added BELOW the original and never
 * replace it. The two shortcut buttons open Medium or Large directly.
 */
export function DepthControl({
  subject,
  openRequest,
}: {
  subject: Subject;
  /** Lets a parent (the term panel) open a depth from outside. */
  openRequest?: DepthKey;
}) {
  const uid = useId().replace(/:/g, "");
  const [depth, setDepth] = useState<DepthKey>("small");
  const [summaryOn, setSummaryOn] = useState(false);

  useEffect(() => {
    if (openRequest) setDepth(openRequest);
  }, [openRequest]);

  const expanded = depth !== "small";
  const plain = useExplain(expanded ? requestFor(subject, depth as "medium" | "large", false) : null);
  const withSummary = useExplain(
    expanded && summaryOn ? requestFor(subject, depth as "medium" | "large", true) : null,
  );
  const current = summaryOn && withSummary.data ? withSummary.data : plain.data;

  const smallText = subject.kind === "section" ? subject.sectionText : "";
  const mediumSeconds = depth === "medium" ? plain.data?.reading_seconds : undefined;
  const largeSeconds = depth === "large" ? plain.data?.reading_seconds : undefined;

  return (
    <div className="mt-3 space-y-3 border-t border-dashed border-border pt-3" data-testid="depth-control">
      <div className="flex flex-wrap items-start gap-x-4 gap-y-2">
        <DepthRadios
          name={`depth-${uid}`}
          legend={COPY.controlLegend}
          value={depth}
          onChange={setDepth}
          smallSeconds={smallText ? readingSeconds(smallText) : null}
          loadedSeconds={{ medium: mediumSeconds, large: largeSeconds }}
        />
        <div className="flex flex-wrap gap-3 text-sm">
          <button
            type="button"
            onClick={() => setDepth("medium")}
            className="text-accent underline underline-offset-2 hover:no-underline"
          >
            {COPY.dontUnderstand}
          </button>
          <button
            type="button"
            onClick={() => setDepth("large")}
            className="text-accent underline underline-offset-2 hover:no-underline"
          >
            {COPY.moreTechnical}
          </button>
        </div>
      </div>

      {expanded ? (
        <ExplainView
          data={current}
          isLoading={plain.isLoading}
          error={plain.error ?? (summaryOn ? withSummary.error : null)}
          onRetry={() => void plain.refetch()}
          summaryOn={summaryOn}
          onSummaryChange={setSummaryOn}
          summaryLoading={summaryOn && withSummary.isLoading}
          depthHeading={depth === "medium" ? COPY.mediumHeading : COPY.largeHeading}
        />
      ) : null}
    </div>
  );
}
