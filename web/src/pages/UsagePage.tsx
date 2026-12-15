import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type UsageGroup } from "../api/client";
import { Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading } from "../components/States";
import { formatMs, formatNumber, formatPercent } from "../lib/format";

const WINDOWS = [
  { hours: 24, label: "Last 24 hours" },
  { hours: 168, label: "Last 7 days" },
  { hours: 720, label: "Last 30 days" },
];

function GroupTable({ caption, groups }: { caption: string; groups: UsageGroup[] }) {
  return (
    <Table
      caption={caption}
      head={
        <tr>
          <Th>Name</Th>
          <Th numeric>Requests</Th>
          <Th numeric>Model calls</Th>
          <Th numeric>Input tokens</Th>
          <Th numeric>Output tokens</Th>
          <Th numeric>Est. cost (USD)</Th>
          <Th numeric>p50</Th>
          <Th numeric>p95</Th>
          <Th numeric>Model cache hits</Th>
          <Th numeric>Provider failed</Th>
        </tr>
      }
    >
      {groups.map((g) => (
        <tr key={g.name}>
          <Td>{g.name}</Td>
          <Td numeric>{formatNumber(g.requests)}</Td>
          <Td numeric>{formatNumber(g.model_calls)}</Td>
          <Td numeric>{formatNumber(g.input_tokens)}</Td>
          <Td numeric>{formatNumber(g.output_tokens)}</Td>
          <Td numeric>{g.estimated_cost_usd.toFixed(4)}</Td>
          <Td numeric>{formatMs(g.latency_p50_ms)}</Td>
          <Td numeric>{formatMs(g.latency_p95_ms)}</Td>
          <Td numeric>{formatPercent(g.model_cache_hit_rate * 100)}</Td>
          <Td numeric>{formatPercent(g.provider_failed_rate * 100)}</Td>
        </tr>
      ))}
    </Table>
  );
}

export default function UsagePage() {
  const [hours, setHours] = useState(24);
  const usage = useQuery({
    queryKey: ["usage", hours],
    queryFn: () => api.getUsage({ window_hours: hours }),
    refetchInterval: 30_000,
  });
  const data = usage.data?.data;

  return (
    <div className="space-y-5">
      <Card
        title="Model usage"
        description="Counts per request: calls, tokens, latency and failures. No question text is stored. Cost is 0 unless a price table is configured; tokens are what the provider reported."
      >
        <label htmlFor="usage-window" className="mr-2 text-sm font-medium">
          Window
        </label>
        <select
          id="usage-window"
          value={hours}
          onChange={(event) => setHours(Number(event.target.value))}
          className="rounded-md border border-border bg-bg px-2 py-1 text-sm"
        >
          {WINDOWS.map((w) => (
            <option key={w.hours} value={w.hours}>
              {w.label}
            </option>
          ))}
        </select>
      </Card>

      {usage.isLoading ? (
        <Loading label="Loading usage" />
      ) : usage.isError ? (
        <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
      ) : !data || data.total.requests === 0 ? (
        <Card>
          <Empty title="No requests in this window" />
        </Card>
      ) : (
        <>
          <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Requests" value={formatNumber(data.total.requests)} />
            <Stat label="Model calls" value={formatNumber(data.total.model_calls)} />
            <Stat label="Model cache hit rate" value={formatPercent(data.total.model_cache_hit_rate * 100)} />
            <Stat label="Provider-failed rate" value={formatPercent(data.total.provider_failed_rate * 100)} />
          </dl>
          <Card title="By mode">
            <GroupTable caption="Usage by retrieval mode" groups={data.by_mode} />
          </Card>
          <Card title="By provider">
            <GroupTable caption="Usage by model provider" groups={data.by_provider} />
          </Card>
          {data.truncated ? (
            <p className="text-xs text-muted">Only the newest rows of this window are counted.</p>
          ) : null}
        </>
      )}
    </div>
  );
}
