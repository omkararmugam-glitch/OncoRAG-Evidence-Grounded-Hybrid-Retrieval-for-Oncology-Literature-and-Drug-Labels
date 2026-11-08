/**
 * Formatters shared across pages.
 *
 * THE RULE THESE ENFORCE: a missing value renders as "not available", never
 * as 0, "-", "unknown" or an empty cell. A defaulted 0.0 in a metrics table
 * is indistinguishable from a measured 0.0, and this dashboard is reporting
 * measurements.
 */
export const NOT_AVAILABLE = "not available";

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_AVAILABLE;
  return value.toLocaleString();
}

export function formatScore(
  value: number | null | undefined,
  digits = 2,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_AVAILABLE;
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(digits)}`;
}

export function formatFixed(
  value: number | null | undefined,
  digits = 3,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_AVAILABLE;
  return value.toFixed(digits);
}

export function formatPercent(
  value: number | null | undefined,
  digits = 1,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_AVAILABLE;
  return `${value.toFixed(digits)}%`;
}

export function formatMs(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_AVAILABLE;
  if (value < 1) return `${value.toFixed(2)} ms`;
  if (value < 1000) return `${Math.round(value)} ms`;
  return `${(value / 1000).toFixed(2)} s`;
}

export function formatInterval(
  interval: { low: number; high: number; kind?: string | null } | null | undefined,
  digits = 3,
): string {
  if (!interval) return NOT_AVAILABLE;
  return `[${interval.low.toFixed(digits)}, ${interval.high.toFixed(digits)}]`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return NOT_AVAILABLE;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return NOT_AVAILABLE;
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Tier name as shown to a reader. */
export const TIER_LABELS: Record<string, string> = {
  patient_facing: "Patient information",
  clinical_reference: "Clinical reference",
  wikipedia_general: "Concept background",
  research_literature: "Research literature",
  clinical_trials: "Trial registry",
};

export function tierLabel(tier: string): string {
  return TIER_LABELS[tier] ?? tier;
}

export const METHOD_LABELS: Record<string, string> = {
  bm25: "BM25 only",
  vector: "Vector only",
  hybrid: "Hybrid (RRF)",
  hybrid_rerank: "Hybrid + rerank",
};

export function methodLabel(method: string): string {
  return METHOD_LABELS[method] ?? method;
}
