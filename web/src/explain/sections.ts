/**
 * Split an answer into its `##` sections WITHOUT changing a character.
 *
 * `segments.map(s => s.markdown).join("")` is always exactly the input; a test
 * pins that, because the original answer must never be altered by the depth
 * control. The control is attached AFTER a section, never inside it.
 */
export interface AnswerSegment {
  heading: string | null;
  markdown: string;
  /** Sections that carry claims. The Sources list and the preamble do not. */
  expandable: boolean;
}

export function splitSections(markdown: string): AnswerSegment[] {
  const parts = markdown.split(/^(?=## )/m).filter((part) => part.length > 0);
  return parts.map((part) => {
    const match = /^## +(.+?)\s*$/m.exec(part.split("\n")[0] ?? "");
    const heading = match ? match[1]!.trim() : null;
    const body = heading ? part.slice(part.indexOf("\n") + 1) : part;
    const isSources = heading !== null && /^sources?$/i.test(heading);
    return {
      heading,
      markdown: part,
      expandable: heading !== null && !isSources && body.trim().length > 0,
    };
  });
}
