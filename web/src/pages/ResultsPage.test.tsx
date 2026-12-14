import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import data from "../../public/results-data/results.json";
import ResultsPage, { type ResultsData } from "./ResultsPage";

describe("ResultsPage", () => {
  it("links every figure to a listed source file", async () => {
    const results = data as ResultsData;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => results }));
    render(
      <QueryClientProvider client={new QueryClient()}>
        <ResultsPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Failure gallery")).toBeInTheDocument();
    for (const table of results.tables)
      for (const row of table.rows)
        for (const cell of row.cells) expect(results.sources[cell.source]).toBeDefined();
    vi.unstubAllGlobals();
  });
});
