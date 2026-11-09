import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Markdown from "react-markdown";
import {
  ArrowRight,
  BookOpen,
  Check,
  Link2,
  Printer,
  Search,
  X,
} from "lucide-react";

import { Badge, Card } from "../components/Primitives";
import { Empty, Loading } from "../components/States";
import { HelpButton } from "../reference/HelpPanel";
import {
  DEPTHS,
  DEPTH_HINTS,
  DEPTH_LABELS,
  type Depth,
  type SearchRecord,
  findPage,
  searchReference,
  snippet,
  tourSteps,
  useDepth,
  usePages,
  useReferenceContent,
  useReferenceReady,
  useTour,
} from "../reference/useReference";

/**
 * The Reference area: Small / Medium / Large, one topic at a time.
 *
 * The content is built, not fetched - see `src/reference/useReference.ts`.
 * Every number on every page came from a placeholder the build resolved
 * against its real source, and the build refuses to emit a page containing a
 * hand-typed fact.
 *
 * The depth lives in the URL (`?depth=medium`) so a link is shareable at the
 * depth the sender was reading, and is mirrored to localStorage so a return
 * visit resumes there. The URL wins when they disagree.
 */
export default function ReferencePage() {
  const { topic } = useParams<{ topic: string }>();
  const [depth, setDepth] = useDepth();
  // The 446 KB payload is fetched on first visit rather than shipped in the
  // initial bundle. Everything below needs it, so the route waits.
  const ready = useReferenceReady();
  if (!ready) return <ReferenceLoading />;
  return <ReferenceReady topic={topic} depth={depth} setDepth={setDepth} />;
}

function ReferenceLoading() {
  return (
    <Card>
      <Loading label="Loading the reference" />
    </Card>
  );
}

function ReferenceReady({
  topic,
  depth,
  setDepth,
}: {
  topic: string | undefined;
  depth: Depth;
  setDepth: (next: Depth) => void;
}) {
  const content = useReferenceContent();
  const pages = usePages(depth);
  const tour = useTour();

  const current = topic ? findPage(topic, depth) : undefined;

  return (
    <div className="space-y-5">
      <ReferenceHeader depth={depth} setDepth={setDepth} />

      {tour.shouldOffer || tour.open ? (
        <Tour open={tour.open} start={tour.start} dismiss={tour.dismiss} depth={depth} />
      ) : null}

      <div className="grid gap-5 lg:grid-cols-[18rem_1fr]">
        <ReferenceNav
          pages={pages}
          depth={depth}
          activeTopic={current?.topic}
          largeOnly={content.large_only_topics}
        />
        <div className="min-w-0">
          {topic ? (
            current ? (
              <Article page={current} depth={depth} setDepth={setDepth} />
            ) : (
              <Empty
                title="No such reference topic"
                hint={`There is no topic called "${topic}". The list on the left is everything that exists.`}
              />
            )
          ) : (
            <TopicIndex pages={pages} depth={depth} onStartTour={tour.start} />
          )}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ header */
function ReferenceHeader({
  depth,
  setDepth,
}: {
  depth: Depth;
  setDepth: (next: Depth) => void;
}) {
  const [query, setQuery] = useState("");
  const results = useMemo(() => searchReference(query, depth), [query, depth]);

  return (
    <Card
      title="Reference"
      description="Three depths of the same material. Every figure on these pages is resolved from the measurement that produced it when the reference is built."
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <fieldset>
          <legend className="mb-1.5 text-xs font-medium uppercase tracking-wide text-muted">
            Depth
          </legend>
          <div
            role="radiogroup"
            aria-label="Reading depth"
            className="inline-flex rounded-md border border-border"
          >
            {DEPTHS.map((option, index) => (
              <button
                key={option}
                type="button"
                role="radio"
                aria-checked={option === depth}
                onClick={() => setDepth(option)}
                title={DEPTH_HINTS[option]}
                className={[
                  "px-3 py-1.5 text-sm",
                  index > 0 ? "border-l border-border" : "",
                  option === depth
                    ? "bg-accent font-medium text-accent-fg"
                    : "hover:bg-surface-2",
                ].join(" ")}
              >
                {DEPTH_LABELS[option]}
              </button>
            ))}
          </div>
          <p className="mt-1 text-xs text-muted">{DEPTH_HINTS[depth]}</p>
        </fieldset>

        <div className="relative w-full sm:max-w-sm">
          <label htmlFor="reference-search" className="sr-only">
            Search the reference
          </label>
          <div className="flex items-center gap-2 rounded-md border border-border bg-bg px-2">
            <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
            <input
              id="reference-search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search the reference"
              className="w-full bg-transparent py-2 text-sm outline-none"
              autoComplete="off"
            />
            {query ? (
              <button
                type="button"
                onClick={() => setQuery("")}
                aria-label="Clear search"
                className="text-muted hover:text-fg"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            ) : null}
          </div>
          {query.trim().length >= 2 ? (
            <SearchResults query={query} results={results} onPick={() => setQuery("")} />
          ) : null}
        </div>
      </div>
    </Card>
  );
}

function SearchResults({
  query,
  results,
  onPick,
}: {
  query: string;
  results: SearchRecord[];
  onPick: () => void;
}) {
  return (
    <div
      className="absolute left-0 right-0 top-full z-30 mt-1 max-h-96 overflow-y-auto rounded-md border border-border bg-surface shadow-lg"
      role="listbox"
      aria-label="Search results"
    >
      <p className="border-b border-border px-3 py-1.5 text-xs text-muted">
        {results.length === 0
          ? "No matches"
          : `${results.length} result${results.length === 1 ? "" : "s"}`}
      </p>
      {results.map((record, index) => (
        <Link
          key={`${record.topic}-${record.depth}-${record.anchor}-${index}`}
          to={
            record.kind === "glossary"
              ? `/reference/glossary?depth=${record.depth}#${record.anchor}`
              : `/reference/${record.topic}?depth=${record.depth}#${record.anchor}`
          }
          onClick={onPick}
          role="option"
          aria-selected={false}
          className="block border-b border-border px-3 py-2 last:border-b-0 hover:bg-surface-2"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-sm font-medium">{record.heading}</span>
            {/* Depth on every result: sending a reader to a depth they did
                not choose without saying so is worse than a worse rank. */}
            <Badge tone="neutral">{DEPTH_LABELS[record.depth]}</Badge>
          </div>
          <p className="truncate text-xs text-muted">{record.title}</p>
          <p className="mt-0.5 line-clamp-2 text-xs text-muted">
            {snippet(record.text, query)}
          </p>
        </Link>
      ))}
    </div>
  );
}

/* --------------------------------------------------------------------- nav */
function ReferenceNav({
  pages,
  depth,
  activeTopic,
  largeOnly,
}: {
  pages: { topic: string; title: string }[];
  depth: Depth;
  activeTopic: string | undefined;
  largeOnly: string[];
}) {
  return (
    <nav aria-label="Reference topics" className="lg:sticky lg:top-20 lg:self-start">
      <ul className="space-y-0.5">
        {pages.map((page) => (
          <li key={page.topic}>
            <Link
              to={`/reference/${page.topic}?depth=${depth}`}
              aria-current={page.topic === activeTopic ? "page" : undefined}
              className={[
                "flex items-center justify-between gap-2 rounded-md px-3 py-1.5 text-sm",
                page.topic === activeTopic
                  ? "bg-accent/10 font-medium text-accent"
                  : "hover:bg-surface-2",
              ].join(" ")}
            >
              <span className="truncate">{page.title}</span>
              {largeOnly.includes(page.topic) ? (
                <Badge tone="neutral">technical</Badge>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/* ------------------------------------------------------------------- index */
function TopicIndex({
  pages,
  depth,
  onStartTour,
}: {
  pages: { topic: string; title: string; summary: string; words: number }[];
  depth: Depth;
  onStartTour: () => void;
}) {
  return (
    <div className="space-y-4">
      <Card
        title={`${DEPTH_LABELS[depth]} reference`}
        description={DEPTH_HINTS[depth]}
      >
        <button
          type="button"
          onClick={onStartTour}
          className="inline-flex items-center gap-2 rounded-md border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          Take the short tour
        </button>
      </Card>
      <div className="grid gap-3 sm:grid-cols-2">
        {pages.map((page) => (
          <Link
            key={page.topic}
            to={`/reference/${page.topic}?depth=${depth}`}
            className="rounded-lg border border-border bg-surface p-4 hover:border-accent/40 hover:bg-surface-2"
          >
            <p className="font-medium">{page.title}</p>
            <p className="mt-1 text-sm text-muted">{page.summary}</p>
            <p className="mt-2 text-xs text-muted">{page.words.toLocaleString()} words</p>
          </Link>
        ))}
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- article */
function Article({
  page,
  depth,
  setDepth,
}: {
  page: ReturnType<typeof findPage> & object;
  depth: Depth;
  setDepth: (next: Depth) => void;
}) {
  const [copied, setCopied] = useState<string | null>(null);
  const bodyRef = useRef<HTMLDivElement>(null);

  // Scroll to the fragment after the body has rendered. Without the effect
  // the browser looks for the anchor before React has put it in the document.
  useEffect(() => {
    const hash = window.location.hash.replace("#", "");
    if (!hash) return;
    const target = document.getElementById(hash);
    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [page.topic, page.depth]);

  const copyLink = async (anchor?: string) => {
    const url = new URL(window.location.href);
    url.searchParams.set("depth", page.depth);
    url.hash = anchor ?? "";
    try {
      await navigator.clipboard.writeText(url.toString());
      setCopied(anchor ?? "page");
      window.setTimeout(() => setCopied(null), 2000);
    } catch {
      // Clipboard access can be denied. The URL is in the address bar
      // already, so this is a convenience, not the only route.
      setCopied(null);
    }
  };

  const mismatchedDepth = page.depth !== depth;

  return (
    <article className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold">{page.title}</h1>
              <Badge tone="neutral">{DEPTH_LABELS[page.depth]}</Badge>
              {page.generated ? <Badge tone="ok">generated</Badge> : null}
            </div>
            <p className="mt-1 text-sm text-muted">{page.summary}</p>
            <p className="mt-2 text-xs text-muted">
              For {page.audience} · {page.words.toLocaleString()} words · last
              verified {page.last_verified}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => copyLink()}
              className="inline-flex items-center gap-1.5 rounded-md border border-border px-2 py-1.5 text-xs hover:bg-surface-2"
            >
              {copied === "page" ? (
                <Check className="h-3.5 w-3.5 text-ok" aria-hidden="true" />
              ) : (
                <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {copied === "page" ? "Copied" : "Copy link"}
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-md border border-border px-2 py-1.5 text-xs hover:bg-surface-2 print:hidden"
            >
              <Printer className="h-3.5 w-3.5" aria-hidden="true" />
              Print
            </button>
          </div>
        </div>

        {mismatchedDepth ? (
          <p className="mt-3 rounded-md border border-warn/40 bg-warn/10 px-3 py-2 text-xs">
            This topic exists only at the {DEPTH_LABELS[page.depth]} depth, so
            that is what is shown. The switcher above still says{" "}
            {DEPTH_LABELS[depth]}.
          </p>
        ) : null}
      </Card>

      {page.anchors.length > 2 ? (
        <Card title="On this page">
          <ul className="space-y-1 text-sm">
            {page.anchors.map((anchor) => (
              <li
                key={anchor.id}
                className={anchor.level > 2 ? "ml-4 text-muted" : undefined}
              >
                <a
                  href={`#${anchor.id}`}
                  className="underline-offset-2 hover:text-accent hover:underline"
                >
                  {anchor.text}
                </a>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      <Card>
        <div ref={bodyRef} className="reference-prose">
          <Markdown
            components={{
              h2: ({ children }) => (
                <Heading level={2} onCopy={copyLink} copied={copied}>
                  {children}
                </Heading>
              ),
              h3: ({ children }) => (
                <Heading level={3} onCopy={copyLink} copied={copied}>
                  {children}
                </Heading>
              ),
            }}
          >
            {page.body}
          </Markdown>
        </div>
      </Card>

      {page.next_depth ? (
        <Card>
          <Link
            to={`/reference/${page.topic}?depth=${page.next_depth}`}
            onClick={() => setDepth(page.next_depth as Depth)}
            className="inline-flex items-center gap-2 text-sm text-accent underline-offset-2 hover:underline"
          >
            Read more: the {DEPTH_LABELS[page.next_depth]} version of this topic
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </Card>
      ) : null}

      {page.placeholders.length > 0 ? (
        <Card
          title="Where the figures on this page came from"
          description="Every number is resolved at build time from the file that measured it. The build fails rather than render a stale one."
        >
          <ul className="space-y-0.5 font-mono text-xs text-muted">
            {page.placeholders.map((expression) => (
              <li key={expression}>{expression}</li>
            ))}
          </ul>
        </Card>
      ) : null}
    </article>
  );
}

function slugify(children: unknown): string {
  const text = Array.isArray(children)
    ? children.map((child) => (typeof child === "string" ? child : "")).join("")
    : typeof children === "string"
      ? children
      : "";
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function Heading({
  level,
  children,
  onCopy,
  copied,
}: {
  level: 2 | 3;
  children: React.ReactNode;
  onCopy: (anchor?: string) => void;
  copied: string | null;
}) {
  const id = slugify(children);
  const Tag = level === 2 ? "h2" : "h3";
  return (
    <Tag id={id} className="group scroll-mt-24">
      {children}
      <button
        type="button"
        onClick={() => onCopy(id)}
        aria-label={`Copy a link to this section`}
        className="ml-2 align-middle text-muted opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 print:hidden"
      >
        {copied === id ? (
          <Check className="inline h-3.5 w-3.5 text-ok" aria-hidden="true" />
        ) : (
          <Link2 className="inline h-3.5 w-3.5" aria-hidden="true" />
        )}
      </button>
      <HelpButton topic={id} label={String(id).replace(/-/g, " ")} />
    </Tag>
  );
}

/* -------------------------------------------------------------------- tour */
function Tour({
  open,
  start,
  dismiss,
  depth,
}: {
  open: boolean;
  start: () => void;
  dismiss: () => void;
  depth: Depth;
}) {
  const steps = useMemo(() => tourSteps(), []);
  const [step, setStep] = useState(0);

  if (!open) {
    return (
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm">
            First time here? A six-step tour covers what this is, how to read
            an answer, and what it will not do.
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={start}
              className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-fg"
            >
              Start the tour
            </button>
            <button
              type="button"
              onClick={dismiss}
              className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
            >
              Skip
            </button>
          </div>
        </div>
      </Card>
    );
  }

  const active = steps[step];
  if (!active) return null;

  return (
    <Card>
      <div
        role="group"
        aria-label={`Tour step ${step + 1} of ${steps.length}`}
        className="space-y-3"
      >
        <div className="flex items-center justify-between">
          <p className="text-xs uppercase tracking-wide text-muted">
            Step {step + 1} of {steps.length}
          </p>
          <button
            type="button"
            onClick={dismiss}
            aria-label="Close the tour"
            className="text-muted hover:text-fg"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div>
          <h2 className="text-base font-semibold">{active.title}</h2>
          <p className="mt-1 text-sm text-muted">{active.summary}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/reference/${active.topic}?depth=${depth}`}
            className="text-sm text-accent underline-offset-2 hover:underline"
          >
            Open this topic
          </Link>
          <div className="ml-auto flex gap-2">
            <button
              type="button"
              onClick={() => setStep((value) => Math.max(0, value - 1))}
              disabled={step === 0}
              className="rounded-md border border-border px-3 py-1.5 text-sm disabled:opacity-40"
            >
              Back
            </button>
            {step + 1 < steps.length ? (
              <button
                type="button"
                onClick={() => setStep((value) => value + 1)}
                className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-fg"
              >
                Next
              </button>
            ) : (
              <button
                type="button"
                onClick={dismiss}
                className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-accent-fg"
              >
                Done
              </button>
            )}
          </div>
        </div>
      </div>
    </Card>
  );
}
