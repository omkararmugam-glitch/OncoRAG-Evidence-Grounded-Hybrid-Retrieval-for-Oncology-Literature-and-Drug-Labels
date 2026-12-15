import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import UsagePage from "./UsagePage";

const group = (name: string) => ({
  name, requests: 4, answer_cache_hits: 1, model_calls: 3, input_tokens: 9000, output_tokens: 700,
  estimated_cost_usd: 0, latency_p50_ms: 1200, latency_p95_ms: 4000, model_cache_hit_rate: 0.333,
  provider_failed_rate: 0, retries: 0,
});

describe("UsagePage", () => {
  it("shows totals per mode and per provider", async () => {
    vi.spyOn(api, "getUsage").mockResolvedValue({
      data: {
        window_hours: 24, total: group("all"), by_mode: [group("classic")], by_provider: [group("ollama")],
        truncated: false, request_id: "r",
      },
      requestId: null, indexVersion: null, cacheStatus: null,
    });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <UsagePage />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("cell", { name: "ollama" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "classic" })).toBeInTheDocument();
    expect(screen.getByText("33.3%", { selector: "p, div, dd, span" })).toBeInTheDocument();
  });
});
