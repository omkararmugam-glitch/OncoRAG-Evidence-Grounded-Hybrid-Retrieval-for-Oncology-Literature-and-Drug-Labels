import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { HelpCircle, X } from "lucide-react";
import { Link } from "react-router-dom";
import Markdown from "react-markdown";

// The glossary comes from the SMALL module so the "?" panel does not pull
// the 49 reference pages into the initial bundle. Topic lookup is lazy: it is
// only reachable once the Reference route has loaded the content.
import { type Depth, type GlossaryTerm, definitionFor, findTerm } from "./glossary";
import { DEPTH_LABELS, findPageIfLoaded, useDepth } from "./useReference";

/**
 * The "?" side panel, and the context that lets any component open it.
 *
 * WHY A CONTEXT RATHER THAN A PROP. The "?" icons sit on citation chips, the
 * refusal notice, tier headings, four columns of the Evidence trace, the
 * confidence-interval displays and the synthetic-questions label - which are
 * in six different pages at four different nesting depths. Threading an
 * `onOpenHelp` prop to all of them would mean every intermediate component
 * knew about a feature it does not use.
 *
 * THE DEFINITION SHOWN IS THE READER'S CURRENT DEPTH. Someone reading at
 * Small gets the short definition; the same icon at Large gets the technical
 * note. All three come from `docs/reference/glossary.yml` - one file, so the
 * panel and the Reference page cannot disagree, which a test asserts.
 */

interface HelpRequest {
  kind: "term" | "topic";
  id: string;
}

interface HelpContextValue {
  open: (request: HelpRequest) => void;
  close: () => void;
  current: HelpRequest | null;
}

const HelpContext = createContext<HelpContextValue | null>(null);

export function HelpProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<HelpRequest | null>(null);

  const open = useCallback((request: HelpRequest) => setCurrent(request), []);
  const close = useCallback(() => setCurrent(null), []);

  const value = useMemo(() => ({ open, close, current }), [open, close, current]);

  return (
    <HelpContext.Provider value={value}>
      {children}
      <HelpPanel />
    </HelpContext.Provider>
  );
}

export function useHelp(): HelpContextValue {
  const context = useContext(HelpContext);
  if (context === null) {
    // A thrown error rather than a silent no-op, for code that genuinely
    // needs the panel: a "?" icon that does nothing looks like it works.
    throw new Error("useHelp must be used inside a HelpProvider");
  }
  return context;
}

/**
 * The panel if there is one, null if there is not.
 *
 * `HelpButton` uses this rather than `useHelp` so that a component carrying a
 * "?" icon still renders without a provider. That matters most for
 * `AnswerMarkdown`, whose whole contract is that the generated text renders
 * correctly even when the interactive affordances around it do not - an
 * optional help icon must not be able to take an answer down with it. It also
 * keeps that component unit-testable on its own, which is how this was found.
 */
function useOptionalHelp(): HelpContextValue | null {
  return useContext(HelpContext);
}

/**
 * The "?" button. Small, unobtrusive, and labelled for a screen reader with
 * what it will explain rather than just "help".
 */
export function HelpButton({
  term,
  topic,
  label,
  className,
}: {
  term?: string;
  topic?: string;
  label: string;
  className?: string;
}) {
  const help = useOptionalHelp();
  const target: HelpRequest | null = term
    ? { kind: "term", id: term }
    : topic
      ? { kind: "topic", id: topic }
      : null;
  // No provider, or nothing to explain: render nothing rather than a button
  // that cannot do anything.
  if (target === null || help === null) return null;
  const { open } = help;

  return (
    <button
      type="button"
      onClick={() => open(target)}
      aria-label={`What does ${label} mean?`}
      title={`What does ${label} mean?`}
      className={
        className ??
        "ml-1 inline-flex align-baseline text-muted hover:text-accent focus-visible:text-accent"
      }
    >
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
    </button>
  );
}

function RelatedTerms({ term, depth }: { term: GlossaryTerm; depth: Depth }) {
  const { open } = useHelp();
  const related = (term.related ?? [])
    .map((id) => findTerm(id))
    .filter((item): item is GlossaryTerm => Boolean(item));
  if (related.length === 0) return null;
  return (
    <div className="mt-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted">
        Related
      </p>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        {related.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => open({ kind: "term", id: item.id })}
            className="rounded-full border border-border bg-surface-2 px-2 py-0.5 text-xs hover:bg-surface"
          >
            {item.term}
          </button>
        ))}
      </div>
      <p className="mt-1 text-[0.7rem] text-muted">
        Showing the {DEPTH_LABELS[depth]} definition, matching the depth you
        are reading.
      </p>
    </div>
  );
}

function HelpPanel() {
  const { current, close } = useHelp();
  const [depth] = useDepth();

  // Escape closes, which is the one keyboard behaviour a panel must have.
  useEffect(() => {
    if (current === null) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [current, close]);

  if (current === null) return null;

  const term = current.kind === "term" ? findTerm(current.id) : undefined;
  const page = current.kind === "topic" ? findPageIfLoaded(current.id, depth) : undefined;

  const heading = term?.term ?? page?.title ?? current.id;
  const seeAlso = term?.see_also ?? [];

  return (
    <>
      {/* A click target behind the panel, not a visual overlay: dimming the
          page would hide the thing the reader is asking about. */}
      <button
        type="button"
        aria-hidden="true"
        tabIndex={-1}
        onClick={close}
        className="fixed inset-0 z-40 cursor-default"
      />
      <aside
        role="dialog"
        aria-modal="false"
        aria-label={`Explanation: ${heading}`}
        className="fixed right-0 top-0 z-50 flex h-full w-full max-w-sm flex-col border-l border-border bg-surface shadow-xl"
      >
        <div className="flex items-start justify-between gap-2 border-b border-border px-4 py-3">
          <div className="min-w-0">
            <p className="text-xs uppercase tracking-wide text-muted">
              {current.kind === "term" ? "Glossary" : "Reference"} ·{" "}
              {DEPTH_LABELS[depth]}
            </p>
            <h2 className="truncate text-base font-semibold">{heading}</h2>
          </div>
          <button
            type="button"
            onClick={close}
            aria-label="Close explanation"
            className="rounded-md border border-border p-1.5 hover:bg-surface-2"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 py-4 text-sm">
          {term ? (
            <>
              <div className="reference-prose">
                <Markdown>{definitionFor(term, depth)}</Markdown>
              </div>
              <RelatedTerms term={term} depth={depth} />
            </>
          ) : page ? (
            <>
              <p className="text-muted">{page.summary}</p>
              <div className="reference-prose mt-3">
                <Markdown>{page.body.slice(0, 1400)}</Markdown>
              </div>
            </>
          ) : (
            <p className="text-muted">
              No explanation is available for <code>{current.id}</code>. This is
              a missing glossary entry rather than a missing concept; it is
              worth reporting.
            </p>
          )}

          {seeAlso.length > 0 ? (
            <div className="mt-5 border-t border-border pt-3">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">
                Read more
              </p>
              <ul className="mt-1.5 space-y-1">
                {seeAlso.map((topic) => {
                  const target = findPageIfLoaded(topic, depth);
                  if (!target) return null;
                  return (
                    <li key={topic}>
                      <Link
                        to={`/reference/${topic}?depth=${target.depth}`}
                        onClick={close}
                        className="text-accent underline-offset-2 hover:underline"
                      >
                        {target.title}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}

          {current.kind === "term" ? (
            <div className="mt-5 border-t border-border pt-3">
              <Link
                to={`/reference/glossary?depth=${depth}#${current.id}`}
                onClick={close}
                className="text-xs text-accent underline-offset-2 hover:underline"
              >
                Open in the full glossary
              </Link>
            </div>
          ) : null}
        </div>
      </aside>
    </>
  );
}
