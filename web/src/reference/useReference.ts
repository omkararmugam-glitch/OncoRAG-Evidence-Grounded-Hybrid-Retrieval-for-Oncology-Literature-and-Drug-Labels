import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

// content.json (252 KB) and search-index.json (194 KB) are loaded ON
// DEMAND, not imported. They are only needed by the Reference route, and a
// static import put all of it in the initial bundle - 547 KB for someone who
// opened the Ask page. The glossary, which the "?" panel needs everywhere,
// lives in ./glossary.ts and is small enough to import eagerly.
import { type Depth as GlossaryDepth, type GlossaryTerm, definitionFor, findTerm, glossary } from "./glossary";

export { definitionFor, findTerm };
export type { GlossaryTerm };

/**
 * The reference content, the depth preference, and the client-side search.
 *
 * CONTENT IS BUILT, NOT FETCHED. `content.json` is produced by
 * `scripts/build_reference.py`, which resolves every `{{placeholder}}` from
 * its real source and refuses to emit a page containing a hand-typed fact.
 * The browser therefore cannot show a stale number unless the build shipped
 * one, and the build will not.
 *
 * DEPTH LIVES IN THE URL, and is mirrored to localStorage. That order
 * matters: a link someone shares must open at the depth they were reading, so
 * the URL wins, and the stored preference only supplies a default when the
 * URL says nothing. The reverse - storage winning - would mean a shared link
 * opened at the recipient's depth instead of the sender's, which makes the
 * link useless for its one purpose.
 */

export type Depth = GlossaryDepth;

export interface Anchor {
  id: string;
  text: string;
  level: number;
}

export interface ReferencePage {
  topic: string;
  depth: Depth;
  title: string;
  summary: string;
  audience: string;
  last_verified: string;
  depends_on: string[];
  body: string;
  words: number;
  reading_grade: number;
  placeholders: string[];
  generated: boolean;
  next_depth: Depth | null;
  anchors: Anchor[];
}


interface ReferenceContent {
  depths: Depth[];
  core_topics: string[];
  large_only_topics: string[];
  pages: ReferencePage[];
  glossary: GlossaryTerm[];
  placeholder_sources: Record<string, string>;
}

export interface SearchRecord {
  kind: "page" | "glossary";
  topic: string;
  depth: Depth;
  title: string;
  heading: string;
  anchor: string;
  text: string;
}

let content: ReferenceContent | null = null;
let searchIndex: SearchRecord[] = [];
let loading: Promise<void> | null = null;

/** Load the reference payload once, on demand. */
export function loadReference(): Promise<void> {
  if (content !== null) return Promise.resolve();
  if (loading !== null) return loading;
  loading = Promise.all([
    import("./content.json"),
    import("./search-index.json"),
  ]).then(([contentModule, searchModule]) => {
    content = contentModule.default as unknown as ReferenceContent;
    searchIndex = searchModule.default as unknown as SearchRecord[];
  });
  return loading;
}

/**
 * Block until the payload is present, for the components that need it.
 *
 * Throws if called before `loadReference()` resolved. That is deliberate: the
 * Reference route awaits the load before rendering, so reaching this with
 * nothing loaded is a wiring mistake, and a silent empty reference would look
 * like a reference with no content in it.
 */
function requireContent(): ReferenceContent {
  if (content === null) {
    throw new Error(
      "The reference content is not loaded. Call loadReference() first - the " +
        "Reference route does this before rendering.",
    );
  }
  return content;
}

const DEPTH_KEY = "clinicalrag.referenceDepth";
const TOUR_KEY = "clinicalrag.referenceTourSeen";

export const DEPTHS: Depth[] = ["small", "medium", "large"];
export const DEPTH_LABELS: Record<Depth, string> = {
  small: "Small",
  medium: "Medium",
  large: "Large",
};
export const DEPTH_HINTS: Record<Depth, string> = {
  small: "about 2 minutes, plain language",
  medium: "about 15 minutes, with worked examples",
  large: "technical reference",
};

function isDepth(value: string | null): value is Depth {
  return value === "small" || value === "medium" || value === "large";
}

function storedDepth(): Depth | null {
  try {
    const value = localStorage.getItem(DEPTH_KEY);
    return isDepth(value) ? value : null;
  } catch {
    // Private browsing, or blocked site data. A missing preference is not a
    // problem; a thrown accessor would be.
    return null;
  }
}

/** The depth, from the URL first and the stored preference second. */
export function useDepth(): [Depth, (next: Depth) => void] {
  const [params, setParams] = useSearchParams();
  const fromUrl = params.get("depth");

  const depth: Depth = isDepth(fromUrl) ? fromUrl : (storedDepth() ?? "small");

  // If a REFERENCE url did not specify a depth, put the resolved one in it,
  // so the address bar always reflects what is on screen and is shareable.
  //
  // Scoped to /reference on purpose. Writing the parameter unconditionally
  // left `/ask?depth=small` in the address bar - a reference setting leaking
  // into the shareable link of a page that has no depths.
  useEffect(() => {
    if (!window.location.pathname.startsWith("/reference")) return;
    if (!isDepth(fromUrl)) {
      const next = new URLSearchParams(params);
      next.set("depth", depth);
      setParams(next, { replace: true });
    }
  }, [fromUrl, depth, params, setParams]);

  const setDepth = useCallback(
    (next: Depth) => {
      try {
        localStorage.setItem(DEPTH_KEY, next);
      } catch {
        /* the URL still carries it; the preference is a convenience */
      }
      const updated = new URLSearchParams(params);
      updated.set("depth", next);
      setParams(updated);
    },
    [params, setParams],
  );

  return [depth, setDepth];
}

/**
 * A page lookup that returns undefined rather than throwing when the content
 * has not loaded.
 *
 * Used by the "?" panel, which can be opened from any page - including one
 * where the Reference route has never been visited and the payload is
 * therefore absent. Returning undefined lets the panel show the glossary
 * entry and omit the "read more" links, which is the right degradation.
 */
export function findPageIfLoaded(
  topic: string,
  depth: Depth,
): ReferencePage | undefined {
  if (content === null) return undefined;
  return findPage(topic, depth);
}

/** True once the payload is in, so a route can render rather than wait. */
export function useReferenceReady(): boolean {
  const [ready, setReady] = useState(content !== null);
  useEffect(() => {
    if (ready) return;
    let cancelled = false;
    loadReference().then(() => {
      if (!cancelled) setReady(true);
    });
    return () => {
      cancelled = true;
    };
  }, [ready]);
  return ready;
}

export function useReferenceContent() {
  return requireContent();
}

/** Pages available at a depth, in reading order. */
export function usePages(depth: Depth): ReferencePage[] {
  return useMemo(() => {
    const reference = requireContent();
    const order = [...reference.core_topics, ...reference.large_only_topics];
    return reference.pages
      .filter((page) => page.depth === depth)
      .sort((a, b) => order.indexOf(a.topic) - order.indexOf(b.topic));
  }, [depth]);
}

export function findPage(topic: string, depth: Depth): ReferencePage | undefined {
  const reference = requireContent();
  return (
    reference.pages.find((page) => page.topic === topic && page.depth === depth) ??
    // A Large-only topic requested at Small or Medium falls back to Large
    // rather than 404ing, because the depth switcher is global and a reader
    // on Small who follows a link to `pipeline` should get the page that
    // exists, with the switcher showing where they landed.
    reference.pages.find((page) => page.topic === topic)
  );
}

/**
 * Search, in the browser, over an index built at build time.
 *
 * Scored rather than filtered: a heading match beats a body match, a whole
 * word beats a substring, and the depth currently being read is preferred so
 * a reader on Small is not sent to a Large page unless that is the only hit.
 * Every result still shows its own depth, because sending someone to a depth
 * they did not choose without saying so is worse than a slightly worse rank.
 */
export function searchReference(
  query: string,
  preferredDepth: Depth,
  limit = 25,
): SearchRecord[] {
  const trimmed = query.trim().toLowerCase();
  if (trimmed.length < 2) return [];
  const terms = trimmed.split(/\s+/).filter(Boolean);

  // Glossary records are in the built index too; `glossary` is imported for
  // the panel's use and referenced here so the two stay in one module graph.
  void glossary.length;

  const scored = searchIndex
    .map((record) => {
      const heading = record.heading.toLowerCase();
      const title = record.title.toLowerCase();
      const text = record.text.toLowerCase();
      let score = 0;
      for (const term of terms) {
        const wordBoundary = new RegExp(`\\b${term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`);
        if (heading.includes(term)) score += wordBoundary.test(heading) ? 12 : 8;
        if (title.includes(term)) score += 6;
        if (text.includes(term)) score += wordBoundary.test(text) ? 3 : 1;
      }
      if (score === 0) return null;
      if (record.depth === preferredDepth) score += 4;
      if (record.kind === "glossary") score += 2;
      return { record, score };
    })
    .filter((entry): entry is { record: SearchRecord; score: number } => entry !== null)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit);

  return scored.map((entry) => entry.record);
}

/** A short snippet around the first matching term, for the results list. */
export function snippet(text: string, query: string, width = 150): string {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const lowered = text.toLowerCase();
  let at = -1;
  for (const term of terms) {
    at = lowered.indexOf(term);
    if (at !== -1) break;
  }
  if (at === -1) return text.slice(0, width);
  const start = Math.max(0, at - Math.floor(width / 3));
  return (start > 0 ? "…" : "") + text.slice(start, start + width) + "…";
}

/** The first-run tour. Six steps, skippable, re-openable. */
export function useTour() {
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(true);

  useEffect(() => {
    try {
      setSeen(localStorage.getItem(TOUR_KEY) === "true");
    } catch {
      // Storage unavailable: show the tour. An unseen first-run tour is a
      // minor annoyance; silently skipping it for everyone in a private
      // window is a feature that does not work.
      setSeen(false);
    }
  }, []);

  const dismiss = useCallback(() => {
    try {
      localStorage.setItem(TOUR_KEY, "true");
    } catch {
      /* re-openable from the Reference page either way */
    }
    setSeen(true);
    setOpen(false);
  }, []);

  return {
    shouldOffer: !seen,
    open,
    start: () => setOpen(true),
    dismiss,
  };
}

/**
 * The tour, built FROM the Small content rather than written again.
 *
 * Six steps maximum. Each step is a Small page's title and summary, so the
 * tour cannot drift from the reference it introduces - which is the same rule
 * the glossary follows for the same reason.
 */
export function tourSteps(): { topic: string; title: string; summary: string }[] {
  const reference = requireContent();
  const wanted = [
    "what-this-is",
    "how-to-read-an-answer",
    "citations",
    "refusals",
    "limitations",
    "ask-better-questions",
  ];
  return wanted
    .map((topic) => reference.pages.find((p) => p.topic === topic && p.depth === "small"))
    .filter((page): page is ReferencePage => Boolean(page))
    .slice(0, 6)
    .map((page) => ({
      topic: page.topic,
      title: page.title,
      summary: page.summary,
    }));
}
