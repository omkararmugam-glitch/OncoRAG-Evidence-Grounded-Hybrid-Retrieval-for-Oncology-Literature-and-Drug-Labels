import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Badge } from "./Primitives";

/**
 * Index version, readiness and mode, in the header on every page.
 *
 * The MODE matters more than it looks: `retrieval_only` means no language
 * model is available, so the Ask page will show retrieval results with a
 * notice rather than prose. Surfacing that in the header means a reader is
 * not surprised by it after typing a question.
 */
export function ReadinessPill() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["readiness"],
    queryFn: () => api.getReadiness(),
    refetchInterval: 30_000,
    staleTime: 15_000,
  });

  if (isLoading) {
    return <Badge tone="neutral">checking…</Badge>;
  }
  if (isError || !data) {
    return <Badge tone="danger">API unreachable</Badge>;
  }

  const readiness = data.data;

  // `components` and `index_version` are REQUIRED by the schema, so this
  // defensiveness is not about the current API - it is about a rolling
  // deploy, where a new web container can briefly talk to an older API.
  //
  // This renders in the header of EVERY page, so an exception here does not
  // degrade one view: React unmounts the whole tree and the reader gets a
  // blank screen that no longer has the safety banner on it. That is exactly
  // how the e2e specs first failed - a fixture omitted `components` and all
  // 28 tests reported an empty page - and a blank page is the one failure
  // mode this console must not have.
  const components = readiness.components ?? [];
  const indexVersion = readiness.index_version ?? "";

  return (
    <div className="flex items-center gap-1.5 min-w-0">
      <Badge
        tone={readiness.ready ? "ok" : "warn"}
        title={
          components.length
            ? components
                .map(
                  (c) => `${c.name}: ${c.detail ?? (c.ready ? "ready" : "not ready")}`,
                )
                .join("\n")
            : "Per-component detail is not available from this API version"
        }
      >
        {readiness.ready ? "ready" : "starting"}
      </Badge>
      {readiness.mode === "retrieval_only" ? (
        <Badge
          tone="warn"
          title="No language model is available. Retrieval results are shown without generated prose - a supported mode, not an error."
        >
          retrieval only
        </Badge>
      ) : null}
      <Badge
        tone="neutral"
        className="hidden sm:inline-flex font-mono"
        title="Version of the loaded index. Every answer is relative to this corpus."
      >
        idx {indexVersion ? indexVersion.slice(0, 8) : "not available"}
      </Badge>
    </div>
  );
}
