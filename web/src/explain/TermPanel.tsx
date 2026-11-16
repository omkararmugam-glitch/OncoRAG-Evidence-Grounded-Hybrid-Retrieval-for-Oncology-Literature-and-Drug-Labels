import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api, type GlossaryTerm } from "../api/client";
import { ErrorState, Loading } from "../components/States";
import { COPY, type DepthKey } from "./copy";
import { DepthRadios } from "./DepthControl";
import { ExplainView } from "./ExplainView";
import { useExplain } from "./useExplain";

/**
 * The glossary terms a rendered answer can mark, and the way to open one.
 *
 * Provided once near the root. `AnswerMarkdown` reads it OPTIONALLY: with no
 * provider (a unit test, a failed glossary request) the answer renders with
 * no marked terms and nothing else changes.
 */
interface TermContextValue {
  terms: GlossaryTerm[];
  open: (term: string) => void;
}

export const TermContext = createContext<TermContextValue | null>(null);

export function useOptionalTerms(): TermContextValue | null {
  return useContext(TermContext);
}

export function TermProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<string | null>(null);
  const trigger = useRef<HTMLElement | null>(null);

  const glossary = useQuery({
    queryKey: ["glossary"],
    queryFn: async () => (await api.getGlossary()).data,
    staleTime: Infinity,
    retry: false,
  });

  const open = useCallback((term: string) => {
    trigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setCurrent(term);
  }, []);
  const close = useCallback(() => {
    setCurrent(null);
    // Return focus to what opened the panel; a keyboard reader is otherwise
    // dropped at the top of the page.
    trigger.current?.focus();
  }, []);

  const value = useMemo(
    () => ({ terms: glossary.data?.terms ?? [], open }),
    [glossary.data, open],
  );

  return (
    <TermContext.Provider value={value}>
      {children}
      {current !== null ? <TermPanel term={current} onClose={close} /> : null}
    </TermContext.Provider>
  );
}

function SmallDefinition({
  term,
  onShowPassages,
}: {
  term: string;
  onShowPassages: () => void;
}) {
  const query = useQuery({
    queryKey: ["glossary", term],
    queryFn: async () => (await api.getGlossaryTerm(term)).data,
    staleTime: Infinity,
    retry: false,
  });

  if (query.isLoading) return <Loading label={COPY.glossaryLoading} />;
  if (query.error) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const entry = query.data;
  if (!entry) return null;

  if (entry.status !== "defined" || !entry.definition) {
    return (
      <div className="space-y-2 text-sm">
        <p className="font-medium">{COPY.noDefinition}</p>
        <p className="text-muted">{COPY.noDefinitionHint}</p>
        {entry.kind === "stage" ? <p className="text-muted">{COPY.stageNote}</p> : null}
        <button
          type="button"
          onClick={onShowPassages}
          className="text-accent underline underline-offset-2 hover:no-underline"
        >
          {COPY.showPassages}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-2 text-sm">
      <blockquote className="border-l-2 border-accent/50 pl-3 leading-relaxed">
        “{entry.definition}”
      </blockquote>
      {entry.source ? (
        <p className="text-xs text-muted">
          {COPY.definitionFrom}: <span className="font-medium">{entry.source.title}</span> (
          {entry.source.tier}).{" "}
          {entry.source.url ? (
            <a
              href={entry.source.url}
              target="_blank"
              rel="noreferrer noopener"
              className="text-accent underline-offset-2 hover:underline"
            >
              {COPY.sourceLink}
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          ) : (
            COPY.sourceLinkMissing
          )}{" "}
          {entry.source.license ? `${COPY.licenseLabel}: ${entry.source.license}` : COPY.licenseMissing}
        </p>
      ) : null}
    </div>
  );
}

function TermPanel({ term, onClose }: { term: string; onClose: () => void }) {
  const [depth, setDepth] = useState<DepthKey>("small");
  const [summaryOn, setSummaryOn] = useState(false);
  const closeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    closeRef.current?.focus();
  }, [term]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const expanded = depth !== "small";
  const base = expanded ? { term, depth: depth as "medium" | "large", exclude_chunk_ids: [] } : null;
  const plain = useExplain(base ? { ...base, summary: false } : null);
  const withSummary = useExplain(base && summaryOn ? { ...base, summary: true } : null);
  const current = summaryOn && withSummary.data ? withSummary.data : plain.data;

  return (
    <aside
      role="dialog"
      aria-modal="false"
      aria-label={`${COPY.termPanelLabel}: ${term}`}
      className="fixed right-0 top-0 z-50 flex h-full w-full max-w-md flex-col border-l border-border bg-surface shadow-xl"
    >
      <div className="flex items-start justify-between gap-2 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <p className="text-xs uppercase tracking-wide text-muted">{COPY.termPanelLabel}</p>
          <h2 className="truncate text-base font-semibold">{term}</h2>
        </div>
        <button
          ref={closeRef}
          type="button"
          onClick={onClose}
          aria-label={COPY.termClose}
          className="rounded-md border border-border p-1.5 hover:bg-surface-2"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        <DepthRadios
          name="term-depth"
          legend={COPY.controlLegend}
          value={depth}
          onChange={setDepth}
          smallSeconds={null}
          loadedSeconds={{
            medium: depth === "medium" ? plain.data?.reading_seconds : undefined,
            large: depth === "large" ? plain.data?.reading_seconds : undefined,
          }}
        />

        {depth === "small" ? (
          <SmallDefinition term={term} onShowPassages={() => setDepth("medium")} />
        ) : (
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
        )}
      </div>
    </aside>
  );
}

/**
 * Wrap the first occurrence of each glossary term inside plain strings with a
 * button that opens the panel. The visible text is the text as written: the
 * match is returned untouched inside the button.
 */
export function markTerms(
  node: React.ReactNode,
  terms: GlossaryTerm[],
  open: (term: string) => void,
  keyPrefix = "t",
): React.ReactNode {
  if (terms.length === 0) return node;
  const sorted = [...terms].sort((a, b) => b.term.length - a.term.length);
  const escaped = sorted.map((t) => t.term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(`(?<![\\w-])(${escaped.join("|")})(?![\\w-])`, "gi");
  const seen = new Set<string>();
  const byLower = new Map(sorted.map((t) => [t.term.toLowerCase(), t.term]));

  const visit = (child: React.ReactNode, index: number): React.ReactNode => {
    if (typeof child !== "string") return child;
    const out: React.ReactNode[] = [];
    let last = 0;
    let match: RegExpExecArray | null;
    pattern.lastIndex = 0;
    while ((match = pattern.exec(child)) !== null) {
      const canonical = byLower.get(match[1]!.toLowerCase());
      if (!canonical || seen.has(canonical)) continue;
      seen.add(canonical);
      if (match.index > last) out.push(child.slice(last, match.index));
      out.push(
        <button
          key={`${keyPrefix}-${index}-${match.index}`}
          type="button"
          onClick={() => open(canonical)}
          aria-label={`Explain the term ${canonical}`}
          className="cursor-pointer border-b border-dotted border-fg/60 bg-transparent p-0 text-inherit hover:border-accent hover:text-accent"
        >
          {match[1]}
        </button>,
      );
      last = match.index + match[0].length;
    }
    if (out.length === 0) return child;
    if (last < child.length) out.push(child.slice(last));
    return out;
  };

  const nodes = Array.isArray(node) ? node : [node];
  return nodes.map((child, index) => visit(child, index));
}
