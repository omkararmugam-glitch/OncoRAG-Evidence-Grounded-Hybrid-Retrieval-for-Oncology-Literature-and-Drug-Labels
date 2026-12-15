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

/** True only when the server was started with ALLOW_EXPERIMENTAL=1: the local model is not offered otherwise. */
export function useLocalModelAllowed(): boolean {
  const readiness = useQuery({ queryKey: ["readiness"], queryFn: () => api.getReadiness(), staleTime: 15_000 });
  return (readiness.data?.data.experimental_providers ?? []).includes("ollama");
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

/** The server decides (`verified`); the dashboard only repeats it, so the API, CLI and page agree. */
export function unverifiedDraft(response: QueryResponse): boolean {
  return response.verified === false;
}

export function UnverifiedDraftWarning({ response }: { response: QueryResponse }) {
  if (!unverifiedDraft(response)) return null;
  return (
    <Warning title="Unverified draft">
      {`${response.unverified_reason ?? "Its checks did not pass."} Do not treat it as verified.`}
    </Warning>
  );
}
