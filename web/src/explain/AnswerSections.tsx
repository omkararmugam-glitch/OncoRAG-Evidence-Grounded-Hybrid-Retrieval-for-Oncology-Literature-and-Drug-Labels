import { AnswerMarkdown } from "../components/AnswerMarkdown";
import type { ContextBlockRef } from "../api/client";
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
  const segments = splitSections(markdown);

  return (
    <div>
      {segments.map((segment, index) => (
        <div key={index} data-section={segment.heading ?? "preamble"}>
          <AnswerMarkdown
            markdown={segment.markdown}
            blocks={blocks}
            onCitationClick={onCitationClick}
          />
          {segment.expandable && segment.heading ? (
            <DepthControl
              subject={{
                kind: "section",
                sectionId: segment.heading,
                sectionText: segment.markdown,
                question,
                excludeChunkIds,
              }}
            />
          ) : null}
        </div>
      ))}
    </div>
  );
}
