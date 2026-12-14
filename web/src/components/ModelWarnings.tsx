import { useQuery } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { api, type QueryResponse } from "../api/client";

/**
 * Two warnings that no setting can dismiss.
 *
 * The local model was measured and is not recommended (evaluation/results/PROVIDER_COMPARISON.md).
 * A self-corrected answer that did not pass its checks is labelled a draft, never left looking verified.
 */
function Warning({ title, children }: { title: string; children: string }) {
  return (
    <div role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-4 text-sm">
      <div className="flex items-start gap-2">
        <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
        <div>
          <p className="font-medium">{title}</p>
          <p className="mt-1">{children}</p>
        </div>
      </div>
    </div>
  );
}

export function LocalModelWarning({ selected }: { selected: boolean }) {
  // The server's own default may be the local model, so ask it as well as the selector.
  const readiness = useQuery({ queryKey: ["readiness"], queryFn: () => api.getReadiness(), staleTime: 15_000 });
  const serverIsLocal = (readiness.data?.data.components ?? []).some(
    (c) => c.name === "llm" && c.detail?.startsWith("ollama/"),
  );
  if (!selected && !serverIsLocal) return null;
  return (
    <Warning title="Local model: not recommended">
      In testing it passed far fewer questions than Gemini, and it once showed a statement that reversed its cited source
      without the checks noticing. Read the cited passages before believing anything it writes.
    </Warning>
  );
}

/** True when a Self-correct answer must not be read as checked. */
export function unverifiedDraft(response: QueryResponse): boolean {
  const v = response.verification;
  if (!response.self_correct_requested || !v || v.outcome === "withheld") return false;
  const shown = new Set(response.context_blocks.map((b) => b.number));
  const body = response.answer_markdown.split(/^## Sources/m)[0] ?? "";
  const unseen = [...body.matchAll(/\[(\d+)\]/g)].some((m) => !shown.has(Number(m[1])));
  return (
    v.outcome === "skipped_no_quota" || v.outcome === "failed_not_withheld" || (v.blocking ?? 0) > 0 || unseen
  );
}

export function UnverifiedDraftWarning({ response }: { response: QueryResponse }) {
  if (!unverifiedDraft(response)) return null;
  return (
    <Warning title="Unverified draft">
      Self-correct ended without this text passing its checks, or it cites a passage that is not shown here. Do not treat
      it as verified.
    </Warning>
  );
}
