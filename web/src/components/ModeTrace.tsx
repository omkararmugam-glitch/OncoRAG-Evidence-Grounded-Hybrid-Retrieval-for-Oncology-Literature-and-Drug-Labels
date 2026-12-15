import { Card, Table, Td, Th } from "./Primitives";

export const RAG_MODES = [
  { value: "classic", label: "Classic (default)" },
  { value: "adaptive", label: "Adaptive (experimental)" },
  { value: "corrective", label: "Corrective (experimental)" },
  { value: "full", label: "Full (experimental)" },
  { value: "agentic", label: "Agentic (experimental)" },
] as const;

export type RagMode = (typeof RAG_MODES)[number]["value"];

// "" is the server's configured model. The API never substitutes another one for a named provider.
export type ProviderChoice = "" | "gemini" | "ollama";

export function ProviderSelect({
  value,
  onChange,
  disabled,
  allowLocal = false,
}: {
  value: ProviderChoice;
  onChange: (provider: ProviderChoice) => void;
  disabled?: boolean;
  /** Offered only when the server allows experimental providers. */
  allowLocal?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <label htmlFor="llm-provider" className="font-medium">
        Answered by
      </label>
      <select
        id="llm-provider"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value as ProviderChoice)}
        className="rounded-md border border-border bg-bg px-2 py-1 text-sm"
      >
        <option value="">Server default</option>
        <option value="gemini">Gemini</option>
        {allowLocal ? <option value="ollama">Local (Ollama): not recommended</option> : null}
      </select>
    </div>
  );
}

export function ModeSelect({
  value,
  onChange,
  disabled,
}: {
  value: RagMode;
  onChange: (mode: RagMode) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <label htmlFor="rag-mode" className="font-medium">
        Mode
      </label>
      <select
        id="rag-mode"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value as RagMode)}
        className="rounded-md border border-border bg-bg px-2 py-1 text-sm"
      >
        {RAG_MODES.map((mode) => (
          <option key={mode.value} value={mode.value}>
            {mode.label}
          </option>
        ))}
      </select>
    </div>
  );
}

interface Grade {
  chunk_id: string;
  grade: string;
  score: number | null;
}

interface Trace {
  route?: string | null;
  rule?: string | null;
  llm_calls?: number;
  grades?: Grade[];
  rewrites?: { from: string; to: string }[];
  steps?: { action: string; reason?: string; observation?: unknown; query?: string }[];
  reflection?: { section: string; relevant: string; supported: string; useful: boolean | null }[];
}

/** What a non-classic mode did. Rendered only when the response carries a trace. */
export function ModeTracePanel({ mode, trace }: { mode?: string; trace?: Record<string, unknown> | null }) {
  if (!trace) return null;
  const t = trace as Trace;
  return (
    <Card title="Trace" description={`What the ${mode} mode did for this question.`}>
      <dl className="space-y-1 text-sm">
        {t.route ? (
          <div>
            <dt className="inline font-medium">Route: </dt>
            <dd className="inline">
              {t.route} ({t.rule})
            </dd>
          </div>
        ) : null}
        <div>
          <dt className="inline font-medium">Model calls: </dt>
          <dd className="inline">{t.llm_calls ?? 0}</dd>
        </div>
      </dl>

      {t.rewrites?.length ? (
        <>
          <h3 className="mt-3 text-sm font-medium">Query rewrites</h3>
          <ul className="list-disc pl-5 text-sm">
            {t.rewrites.map((r) => (
              <li key={r.to}>{r.to}</li>
            ))}
          </ul>
        </>
      ) : null}

      {t.steps?.length ? (
        <>
          <h3 className="mt-3 text-sm font-medium">Steps</h3>
          <ol className="list-decimal pl-5 text-sm">
            {t.steps.map((s, i) => (
              <li key={i}>
                <span className="font-mono">{s.action}</span>
                {s.reason ? `: ${s.reason}` : ""}
                <span className="text-muted"> → {String(s.observation ?? s.query ?? "")}</span>
              </li>
            ))}
          </ol>
        </>
      ) : null}

      {t.reflection?.length ? (
        <>
          <h3 className="mt-3 text-sm font-medium">Reflection</h3>
          <ul className="list-disc pl-5 text-sm">
            {t.reflection.map((r) => (
              <li key={r.section}>
                {r.section}: relevant {r.relevant}, supported: {r.supported}, useful:{" "}
                {r.useful === null ? "not checked" : r.useful ? "yes" : "no"}
              </li>
            ))}
          </ul>
        </>
      ) : null}

      {t.grades?.length ? (
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer font-medium">Chunk grades ({t.grades.length})</summary>
          <Table
            caption="Chunk grades"
            head={
              <tr>
                <Th>Chunk</Th>
                <Th>Grade</Th>
                <Th numeric>Score</Th>
              </tr>
            }
          >
            {t.grades.map((g, i) => (
              <tr key={i}>
                <Td className="break-all font-mono text-xs">{g.chunk_id}</Td>
                <Td>{g.grade}</Td>
                <Td numeric>{g.score ?? ""}</Td>
              </tr>
            ))}
          </Table>
        </details>
      ) : null}
    </Card>
  );
}
