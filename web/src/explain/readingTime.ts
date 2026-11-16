const WORDS_PER_MINUTE = 200; // same figure the API uses for its own estimate

export function readingSeconds(text: string): number {
  const words = (text.match(/\S+/g) ?? []).length;
  return words === 0 ? 0 : Math.max(1, Math.round((words / WORDS_PER_MINUTE) * 60));
}

/** "about 40 sec" / "about 2 min", or null when there is nothing to read. */
export function readingLabel(seconds: number | null | undefined): string | null {
  if (!seconds || seconds <= 0) return null;
  if (seconds < 60) return `about ${Math.max(10, Math.round(seconds / 10) * 10)} sec`;
  return `about ${Math.round(seconds / 60)} min`;
}
