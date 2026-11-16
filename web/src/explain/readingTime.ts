const WORDS_PER_MINUTE = 200; // same figure the API uses for its own estimate

/** Words a reader reads: citation markers and "> " provenance lines are not counted. */
export function contentWords(text: string): number {
  const body = text
    .split("\n")
    .filter((line) => !line.trimStart().startsWith(">"))
    .join("\n")
    .replace(/\[(?:[ML])?\d+\]/g, " ");
  return (body.match(/\S+/g) ?? []).filter((token) => /[A-Za-z0-9]/.test(token)).length;
}

export function readingSeconds(text: string): number {
  const words = contentWords(text);
  return words === 0 ? 0 : Math.max(1, Math.round((words / WORDS_PER_MINUTE) * 60));
}

/** "about 40 sec" / "about 2 min", or null when there is nothing to read. */
export function readingLabel(seconds: number | null | undefined): string | null {
  if (!seconds || seconds <= 0) return null;
  if (seconds < 60) return `about ${Math.max(10, Math.round(seconds / 10) * 10)} sec`;
  return `about ${Math.round(seconds / 60)} min`;
}
