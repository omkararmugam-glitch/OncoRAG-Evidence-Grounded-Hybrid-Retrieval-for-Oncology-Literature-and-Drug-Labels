import Markdown from "react-markdown";
import type { ContextBlockRef } from "../api/client";
import { HelpButton } from "../reference/HelpPanel";
import { markTerms, useOptionalTerms } from "../explain/TermPanel";

/**
 * Renders a generated answer.
 *
 * INVARIANT 2 IS ENFORCED HERE, and the enforcement is mostly a matter of
 * what this component does NOT do:
 *
 *   - it does not trim, truncate, summarise or re-order the text;
 *   - it does not strip the tier headings, the refusal sentence, or the
 *     enforced closing disclaimer lines;
 *   - it does not rewrite citation markers. `[3]` stays `[3]` in the text; the
 *     interactive chip is rendered NEXT TO it, never in place of it, so the
 *     rendered answer still reads exactly as the model wrote it even if
 *     JavaScript for the chips fails.
 *
 * The only transformation is markdown-to-HTML, which is presentation. The
 * string arrives from the API and is handed to the renderer untouched.
 *
 * `react-markdown` does not render raw HTML by default, so a model that
 * emitted a <script> tag would have it displayed as text rather than
 * executed. That default is relied upon deliberately and must not be
 * overridden with `rehype-raw`.
 */
export function AnswerMarkdown({
  markdown,
  blocks,
  onCitationClick,
  chipStyle = "tier",
}: {
  markdown: string;
  blocks?: ContextBlockRef[];
  onCitationClick?: (blockNumber: number) => void;
  /** "tier" names the source type on every chip; "compact" shows a short mark
   *  because the section already carries one tier badge. */
  chipStyle?: "tier" | "compact";
}) {
  const byNumber = new Map((blocks ?? []).map((block) => [block.number, block]));
  // Marked glossary terms. Optional: with no provider the text renders
  // exactly as before. A marked term keeps its visible text unchanged.
  const termContext = useOptionalTerms();
  const mark = (node: React.ReactNode) =>
    termContext ? markTerms(node, termContext.terms, termContext.open) : node;

  return (
    <div className="answer-markdown">
      <Markdown
        components={{
          // Paragraphs and list items are the only places citation markers
          // appear, so the chip augmentation is scoped to them. Everything
          // else renders with the default component.
          p: ({ children }) => (
            <p>{mark(augmentCitations(children, byNumber, onCitationClick, chipStyle))}</p>
          ),
          li: ({ children }) => (
            <li>{mark(augmentCitations(children, byNumber, onCitationClick, chipStyle))}</li>
          ),
        }}
      >
        {markdown}
      </Markdown>
    </div>
  );
}

/**
 * Add a clickable chip after each `[n]` marker, keeping the marker itself.
 *
 * Only string children are scanned. React elements (bold runs, code spans)
 * are passed through untouched, which means a citation inside a bold phrase
 * keeps its marker and simply does not get a chip - the text stays correct,
 * and only the convenience is lost. That is the right trade: the text is the
 * contract, the chip is an affordance.
 */
function augmentCitations(
  children: React.ReactNode,
  byNumber: Map<number, ContextBlockRef>,
  onCitationClick?: (blockNumber: number) => void,
  chipStyle: "tier" | "compact" = "tier",
): React.ReactNode {
  if (!onCitationClick || byNumber.size === 0) return children;

  const nodes = Array.isArray(children) ? children : [children];
  return nodes.flatMap((node, nodeIndex) => {
    if (typeof node !== "string") return [node];

    const parts: React.ReactNode[] = [];
    const pattern = /\[(\d+(?:\s*,\s*\d+)*)\]/g;
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = pattern.exec(node)) !== null) {
      if (match.index > lastIndex) {
        parts.push(node.slice(lastIndex, match.index));
      }
      // The marker itself, unchanged.
      parts.push(match[0]);

      const numbers = match[1]!
        .split(",")
        .map((part) => Number.parseInt(part.trim(), 10))
        .filter((value) => Number.isFinite(value) && byNumber.has(value));

      for (const number of numbers) {
        const block = byNumber.get(number)!;
        parts.push(
          <button
            key={`${nodeIndex}-${match.index}-${number}`}
            type="button"
            onClick={() => onCitationClick(number)}
            title={`Open source ${number}: ${block.title} — ${block.section}`}
            aria-label={`Open cited source ${number}: ${block.title}, section ${block.section}`}
            className="mx-0.5 inline-flex items-center rounded border border-accent/40 bg-accent/10 px-1 text-[0.7rem] font-medium text-accent align-baseline hover:bg-accent/20"
          >
            {chipStyle === "compact" ? "↗" : block.source_tier.replace(/_/g, " ")}
          </button>,
        );
        // A "?" beside the first chip of each marker, explaining what a
        // citation IS rather than what this one points at. Placed outside the
        // chip so the chip's own click target stays a single action.
        parts.push(
          <HelpButton
            key={`${nodeIndex}-${match.index}-${number}-help`}
            term="citation"
            label="a citation"
          />,
        );
      }
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < node.length) parts.push(node.slice(lastIndex));
    return parts.length ? parts : [node];
  });
}
