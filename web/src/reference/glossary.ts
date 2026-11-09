import glossaryJson from "./glossary.json";

/**
 * The glossary alone, imported eagerly.
 *
 * The "?" panel is reachable from every page, so this has to be in the
 * initial bundle - but the 49 reference pages and the 194 KB search index do
 * not, and `useReference.ts` loads those on demand. Splitting the import is
 * the whole reason this module exists separately: a reader who asks one
 * question should not download the reference section to do it.
 *
 * `docs/reference/glossary.yml` remains the single source. A test asserts the
 * tooltip and the Reference page show identical text.
 */

export interface GlossaryTerm {
  id: string;
  term: string;
  short: string;
  medium?: string;
  large?: string;
  related?: string[];
  see_also?: string[];
}

export type Depth = "small" | "medium" | "large";

export const glossary = glossaryJson as unknown as GlossaryTerm[];

export function findTerm(id: string): GlossaryTerm | undefined {
  return glossary.find((term) => term.id === id);
}

/** The definition at a depth, falling back downwards when one is absent. */
export function definitionFor(term: GlossaryTerm, depth: Depth): string {
  if (depth === "large") return term.large ?? term.medium ?? term.short;
  if (depth === "medium") return term.medium ?? term.short;
  return term.short;
}
