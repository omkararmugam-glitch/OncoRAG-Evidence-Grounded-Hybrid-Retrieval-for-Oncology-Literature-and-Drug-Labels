import { useQuery } from "@tanstack/react-query";
import { Card, Table, Td, Th } from "../components/Primitives";
import { ErrorState, Loading } from "../components/States";

/**
 * Measured results. Every figure comes from `public/results-data/results.json`, written by
 * scripts/build_results_page.py from committed result files; each one links to its file.
 */
export interface ResultsData {
  tables: {
    title: string;
    note: string;
    columns: string[];
    rows: { label: string; cells: { text: string; source: string }[] }[];
  }[];
  failures: {
    run: string;
    id: string;
    question: string;
    verdict: string;
    reason: string;
    withheld: boolean;
    answer: string;
    chunks: { number: number; title: string; section: string; text: string }[];
    source: string;
  }[];
  sources: Record<string, { date: string; index_id: string; file: string }>;
}

// Not "results/": that is this page's route, and a folder of that name would shadow it on reload.
const BASE = "/results-data/";

async function load(): Promise<ResultsData> {
  const response = await fetch(`${BASE}results.json`);
  if (!response.ok) throw new Error(`The results file is missing (${response.status}).`);
  return (await response.json()) as ResultsData;
}

export default function ResultsPage() {
  const results = useQuery({ queryKey: ["results-file"], queryFn: load, staleTime: Infinity });

  if (results.isLoading) return <Loading label="Loading results" />;
  if (results.isError || !results.data)
    return <ErrorState error={results.error} onRetry={() => results.refetch()} />;
  const { tables, failures, sources } = results.data;
  const href = (source: string) => BASE + (sources[source]?.file ?? "");
  const describe = (source: string) =>
    `${source}, ${sources[source]?.date ?? "undated"}, index ${sources[source]?.index_id ?? "not recorded"}`;
  const runs = [...new Set(failures.map((f) => f.run))];

  return (
    <div className="space-y-5">
      <h1 className="text-lg font-semibold">Measured results</h1>
      {tables.map((t) => {
        const used = [...new Set(t.rows.flatMap((r) => r.cells.map((c) => c.source)))];
        return (
          <Card key={t.title} title={t.title} description={t.note}>
            <Table
              caption={t.title}
              head={
                <tr>
                  {t.columns.map((column, i) => (
                    <Th key={column} numeric={i > 0}>
                      {column}
                    </Th>
                  ))}
                </tr>
              }
            >
              {t.rows.map((row) => (
                <tr key={row.label}>
                  <Td>{row.label}</Td>
                  {row.cells.map((cell, i) => (
                    <Td key={i} numeric>
                      {cell.text ? (
                        <a className="underline decoration-dotted" href={href(cell.source)} title={describe(cell.source)}>
                          {cell.text}
                        </a>
                      ) : null}
                    </Td>
                  ))}
                </tr>
              ))}
            </Table>
            <ul className="mt-3 space-y-1 text-xs text-muted">
              {used.map((source) => (
                <li key={source}>
                  Source:{" "}
                  <a className="underline" href={href(source)}>
                    {source}
                  </a>{" "}
                  ({sources[source]?.date}, index {sources[source]?.index_id})
                </li>
              ))}
            </ul>
          </Card>
        );
      })}

      <Card title="Failure gallery" description="Every answer that did not pass, with the passages it cited.">
        {runs.map((run) => {
          const mine = failures.filter((f) => f.run === run);
          const source = mine[0]?.source ?? "";
          return (
            <section key={run} className="mb-4">
              <h2 className="text-sm font-semibold">
                {run}: {mine.length} failures
              </h2>
              <p className="mb-2 text-xs text-muted">
                <a className="underline" href={href(source)}>
                  {source}
                </a>{" "}
                ({sources[source]?.date}, index {sources[source]?.index_id})
              </p>
              {mine.map((f) => (
                <details key={`${run}-${f.id}`} className="mb-1 rounded-md border border-border p-2 text-sm">
                  <summary>
                    <span className="font-mono">{f.id}</span> [{f.verdict.replace("fail_", "")}] {f.question}
                  </summary>
                  <p className="mt-2 text-muted">{f.reason}</p>
                  <p className="mt-2 font-medium">{f.withheld ? "Withheld draft (not shown to the reader)" : "Answer"}</p>
                  <p className="whitespace-pre-wrap break-words">{f.answer || "No text."}</p>
                  <p className="mt-2 font-medium">Cited passages: {f.chunks.length}</p>
                  {f.chunks.map((c) => (
                    <blockquote key={c.number} className="mt-1 border-l-2 border-border pl-3 text-xs">
                      <p className="font-medium">
                        [{c.number}] {c.title} / {c.section}
                      </p>
                      <p className="whitespace-pre-wrap break-words text-muted">{c.text}</p>
                    </blockquote>
                  ))}
                </details>
              ))}
            </section>
          );
        })}
      </Card>
    </div>
  );
}
