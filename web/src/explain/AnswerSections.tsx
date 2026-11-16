import { AnswerMarkdown } from "../components/AnswerMarkdown";
import type { ContextBlockRef } from "../api/client";
import { tierLabel } from "../lib/format";
import { DepthControl } from "./DepthControl";
import { splitSections } from "./sections";

/**
 * The answer, section by section, with a depth control under each section.
 *
 * The answer text is split WITHOUT change (`splitSections` is pinned by a
 * test to reassemble byte for byte) and each piece is rendered by the same
 * `AnswerMarkdown` as before. The control sits after the section; the section
 * itself is never altered, trimmed or replaced.
 */
export function AnswerSections({
  markdown,
  question,
  blocks,
  onCitationClick,
}: {
  markdown: string;
  question: string;
  blocks?: ContextBlockRef[];
  onCitationClick?: (blockNumber: number) => void;
}) {
  const excludeChunkIds = (blocks ?? []).map((block) => block.chunk_id);
  // The chunks THIS section cites: the expansion query is built from their titles and headings.
  const chunkIdsCitedIn = (markdown: string): string[] => {
    const ids: string[] = [];
    for (const match of markdown.matchAll(/\[(\d+)\]/g)) {
      const block = (blocks ?? []).find((b) => b.number === Number.parseInt(match[1]!, 10));
      if (block && !ids.includes(block.chunk_id)) ids.push(block.chunk_id);
    }
    return ids;
  };
  const segments = splitSections(markdown);
  // One tier badge per section when the whole answer rests on one tier; when
  // the answer spans tiers, each citation chip names its own tier instead.
  const tiers = new Set((blocks ?? []).map((block) => block.source_tier));
  const spansTiers = tiers.size > 1;
  const onlyTier = tiers.size === 1 ? [...tiers][0]! : null;

  return (
    <div>
      {segments.map((segment, index) => (
        <div key={index} data-section={segment.heading ?? "preamble"}>
          <AnswerMarkdown
            markdown={segment.markdown}
            blocks={blocks}
            onCitationClick={onCitationClick}
            chipStyle={spansTiers ? "tier" : "compact"}
          />
          {!spansTiers && onlyTier && segment.heading && /\[\d+\]/.test(segment.markdown) ? (
            <p className="mt-1 text-xs text-muted" data-testid="tier-badge">
              Source type for this section: <span className="font-medium">{tierLabel(onlyTier)}</span>
            </p>
          ) : null}
          {segment.expandable && segment.heading ? (
            <DepthControl
              subject={{
                kind: "section",
                sectionId: segment.heading,
                sectionText: segment.markdown,
                question,
                excludeChunkIds,
                sectionChunkIds: chunkIdsCitedIn(segment.markdown),
              }}
            />
          ) : null}
        </div>
      ))}
    </div>
  );
}
