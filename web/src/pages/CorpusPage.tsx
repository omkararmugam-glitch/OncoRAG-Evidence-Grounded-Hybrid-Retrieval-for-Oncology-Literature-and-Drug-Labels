import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChevronLeft, ChevronRight, ExternalLink, Search } from "lucide-react";
import { api } from "../api/client";
import { Badge, Button, Card, Stat, Table, Td, Th } from "../components/Primitives";
import { Empty, ErrorState, Loading, NotAvailable } from "../components/States";
import {
  formatDateTime,
  formatNumber,
  formatPercent,
  tierLabel,
} from "../lib/format";

/**
 * Corpus browser.
 *
 * Invariant 5 governs this page: filters, sorting, search and pagination are
 * all SERVER-side, and the page size is capped by the API schema. The browser
 * never holds more than one page of a 4,167-document corpus, and the filter
 * dropdowns are populated from a small `/corpus/facets` response rather than
 * by downloading rows to derive distinct values.
 *
 * Filter state lives in the URL, so a particular view is a shareable link.
 */
export default function CorpusPage() {
  const [params, setParams] = useSearchParams();
  const [searchDraft, setSearchDraft] = useState(params.get("search") ?? "");
  const [selected, setSelected] = useState<string | null>(null);

  const page = Number(params.get("page") ?? 1);
  const tier = params.get("tier") ?? "";
  const cancerType = params.get("cancer_type") ?? "";
  const source = params.get("source") ?? "";
  const search = params.get("search") ?? "";
  const sort = params.get("sort") ?? "title";
  const order = params.get("order") ?? "asc";

  function update(next: Record<string, string | number | null>) {
    const merged = new URLSearchParams(params);
    for (const [key, value] of Object.entries(next)) {
      if (value === null || value === "") merged.delete(key);
      else merged.set(key, String(value));
    }
    // Any filter change invalidates the current page number: page 7 of an
    // unfiltered corpus is rarely page 7 of a filtered one.
    if (!("page" in next)) merged.set("page", "1");
    setParams(merged);
  }

  const stats = useQuery({
    queryKey: ["corpus-stats"],
    queryFn: () => api.getCorpusStats(),
  });

  const facets = useQuery({
    queryKey: ["corpus-facets"],
    queryFn: () => api.getCorpusFacets(),
  });

  const documents = useQuery({
    queryKey: ["documents", { page, tier, cancerType, source, search, sort, order }],
    queryFn: () =>
      api.getDocuments({
        page,
        page_size: 25,
        tier: tier || undefined,
        cancer_type: cancerType || undefined,
        source: source || undefined,
        search: search || undefined,
        sort,
        order,
      }),
  });

  return (
    <div className="space-y-5">
      {stats.isLoading ? (
        <Card>
          <Loading label="Loading corpus statistics" />
        </Card>
      ) : stats.isError ? (
        <ErrorState error={stats.error} onRetry={() => stats.refetch()} />
      ) : stats.data ? (
        <CorpusOverview stats={stats.data.data} />
      ) : null}

      <Card
        title="Documents"
        description="Filtered and paginated on the server. The browser never receives the whole corpus."
      >
        <div className="flex flex-wrap items-end gap-3">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              update({ search: searchDraft });
            }}
            className="flex items-end gap-2"
          >
            <label className="text-sm">
              <span className="mb-1 block text-xs text-muted">Search titles</span>
              <input
                value={searchDraft}
                onChange={(event) => setSearchDraft(event.target.value)}
                placeholder="e.g. trastuzumab"
                maxLength={200}
                className="rounded-md border border-border bg-bg px-3 py-1.5 text-sm"
              />
            </label>
            <Button type="submit" variant="secondary">
              <Search className="h-4 w-4" aria-hidden="true" />
              Search
            </Button>
          </form>

          <FacetSelect
            label="Tier"
            value={tier}
            options={facets.data?.data.tiers ?? []}
            onChange={(value) => update({ tier: value })}
            render={tierLabel}
          />
          <FacetSelect
            label="Cancer type"
            value={cancerType}
            options={facets.data?.data.cancer_types ?? []}
            onChange={(value) => update({ cancer_type: value })}
          />
          <FacetSelect
            label="Source"
            value={source}
            options={facets.data?.data.sources ?? []}
            onChange={(value) => update({ source: value })}
          />
          <FacetSelect
            label="Sort"
            value={`${sort}:${order}`}
            options={[
              "title:asc",
              "title:desc",
              "chunks:desc",
              "chunks:asc",
              "words:desc",
              "tier:asc",
            ]}
            onChange={(value) => {
              const [nextSort, nextOrder] = value.split(":");
              update({ sort: nextSort ?? "title", order: nextOrder ?? "asc" });
            }}
            allowEmpty={false}
            render={(value) => value.replace(":", " ")}
          />
          {(tier || cancerType || source || search) && (
            <Button
              variant="ghost"
              onClick={() => {
                setSearchDraft("");
                setParams(new URLSearchParams());
              }}
            >
              Clear filters
            </Button>
          )}
        </div>

        <div className="mt-4">
          {documents.isLoading ? (
            <Loading label="Loading documents" />
          ) : documents.isError ? (
            <ErrorState error={documents.error} onRetry={() => documents.refetch()} />
          ) : documents.data && documents.data.data.items.length === 0 ? (
            <Empty
              title="No documents match these filters"
              hint="Clear a filter, or search for a different title."
            />
          ) : documents.data ? (
            <>
              <Table
                caption="Corpus documents"
                head={
                  <tr>
                    <Th>Title</Th>
                    <Th>Tier</Th>
                    <Th>Cancer type</Th>
                    <Th>Source</Th>
                    <Th numeric>Words</Th>
                    <Th numeric>Chunks</Th>
                    <Th>Licence</Th>
                  </tr>
                }
              >
                {documents.data.data.items.map((document) => (
                  <tr
                    key={document.document_id}
                    className="cursor-pointer hover:bg-surface-2"
                    onClick={() =>
                      setSelected(
                        selected === document.document_id ? null : document.document_id,
                      )
                    }
                  >
                    <Td>
                      <p className="max-w-sm truncate font-medium">{document.title}</p>
                      <code className="text-[0.7rem] text-muted">
                        {document.document_id}
                      </code>
                    </Td>
                    <Td>
                      <Badge tone="neutral">{tierLabel(document.source_tier)}</Badge>
                    </Td>
                    <Td>{document.cancer_type ?? <NotAvailable hint="No fetch manifest covers this document" />}</Td>
                    <Td className="text-muted">{document.source ?? <NotAvailable />}</Td>
                    <Td numeric>{formatNumber(document.word_count)}</Td>
                    <Td numeric>{formatNumber(document.chunk_count)}</Td>
                    <Td className="max-w-[12rem] truncate text-xs text-muted">
                      {document.license ?? <NotAvailable />}
                    </Td>
                  </tr>
                ))}
              </Table>

              <Pagination
                meta={documents.data.data.meta}
                onPage={(next) => update({ page: next })}
              />
            </>
          ) : null}
        </div>
      </Card>

      {selected ? <DocumentDetailCard documentId={selected} /> : null}
    </div>
  );
}

function FacetSelect({
  label,
  value,
  options,
  onChange,
  render,
  allowEmpty = true,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
  render?: (value: string) => string;
  allowEmpty?: boolean;
}) {
  return (
    <label className="text-sm">
      <span className="mb-1 block text-xs text-muted">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="rounded-md border border-border bg-bg px-2 py-1.5 text-sm"
      >
        {allowEmpty ? <option value="">All</option> : null}
        {options.map((option) => (
          <option key={option} value={option}>
            {render ? render(option) : option}
          </option>
        ))}
      </select>
    </label>
  );
}

function Pagination({
  meta,
  onPage,
}: {
  meta: { page: number; total_pages: number; total_items: number; has_next: boolean; has_previous: boolean };
  onPage: (page: number) => void;
}) {
  return (
    <nav
      aria-label="Pagination"
      className="mt-3 flex items-center justify-between gap-3 text-sm"
    >
      <p className="text-muted">
        Page {meta.page} of {Math.max(meta.total_pages, 1)} ·{" "}
        {formatNumber(meta.total_items)} documents match
      </p>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          disabled={!meta.has_previous}
          onClick={() => onPage(meta.page - 1)}
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          Previous
        </Button>
        <Button
          variant="secondary"
          disabled={!meta.has_next}
          onClick={() => onPage(meta.page + 1)}
        >
          Next
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>
    </nav>
  );
}

function CorpusOverview({ stats }: { stats: Awaited<ReturnType<typeof api.getCorpusStats>>["data"] }) {
  const tierData = stats.tiers.map((tier) => ({
    name: tierLabel(tier.tier),
    documents: tier.documents,
    chunks: tier.chunks,
    share: tier.share_of_documents_percent,
  }));
  const cancerData = stats.cancer_types
    .slice(0, 12)
    .map((entry) => ({ name: entry.label, documents: entry.documents }));

  // One hue per tier, assigned by index. Semantic colour would be misleading
  // here: no tier is "good" or "bad", they are just different sources.
  const palette = ["#1d4ed8", "#0e7490", "#7c3aed", "#b45309", "#15803d"];

  return (
    <Card
      title="Corpus composition"
      description={`${formatNumber(stats.documents)} documents · ${formatNumber(stats.chunks)} chunks · ${formatNumber(stats.words)} indexed words`}
      actions={
        <Badge tone="neutral" className="font-mono">
          idx {stats.index.index_version.slice(0, 10)}
        </Badge>
      }
    >
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat
          label="Largest tier share"
          value={formatPercent(stats.largest_tier_share_percent)}
          hint="target: under 35%"
        />
        <Stat
          label="Largest cancer type"
          value={formatPercent(stats.largest_cancer_type_share_percent)}
          hint="target: under 35%"
        />
        <Stat label="Named cancer types" value={stats.named_cancer_types} hint="target: 10 or more" />
        <Stat
          label="Index built"
          value={formatDateTime(stats.index.built_at)}
        />
      </dl>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-medium">Documents and chunks by tier</h3>
          <div className="h-64" role="img" aria-label="Bar chart of documents and chunks per tier">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tierData} margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 11, fill: "var(--muted)" }}
                  interval={0}
                  angle={-18}
                  textAnchor="end"
                  height={56}
                />
                <YAxis tick={{ fontSize: 11, fill: "var(--muted)" }} />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: 6,
                    color: "var(--fg)",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="documents" name="Documents" radius={[3, 3, 0, 0]}>
                  {tierData.map((_, index) => (
                    <Cell key={index} fill={palette[index % palette.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Table
            className="mt-2"
            caption="Per-tier document and chunk counts"
            head={
              <tr>
                <Th>Tier</Th>
                <Th numeric>Docs</Th>
                <Th numeric>Chunks</Th>
                <Th numeric>Chunks/doc</Th>
                <Th numeric>Share</Th>
              </tr>
            }
          >
            {stats.tiers.map((tier) => (
              <tr key={tier.tier}>
                <Td>{tierLabel(tier.tier)}</Td>
                <Td numeric>{formatNumber(tier.documents)}</Td>
                <Td numeric>{formatNumber(tier.chunks)}</Td>
                <Td numeric>{tier.chunks_per_document.toFixed(1)}</Td>
                <Td numeric>{formatPercent(tier.share_of_documents_percent)}</Td>
              </tr>
            ))}
          </Table>
        </div>

        <div>
          <h3 className="mb-2 text-sm font-medium">Documents by cancer type</h3>
          <div className="h-64" role="img" aria-label="Bar chart of documents per cancer type">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={cancerData}
                layout="vertical"
                margin={{ top: 4, right: 12, bottom: 4, left: 8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: "var(--muted)" }} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={132}
                  tick={{ fontSize: 10, fill: "var(--muted)" }}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: 6,
                    color: "var(--fg)",
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="documents" name="Documents" fill="#1d4ed8" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {stats.chunk_sizes ? (
            <div className="mt-2 rounded-md border border-border bg-surface-2 p-3 text-xs">
              <p className="font-medium">Chunk sizes</p>
              <p className="mt-1 text-muted">
                median {stats.chunk_sizes.median_tokens.toFixed(0)} tokens, p95{" "}
                {stats.chunk_sizes.p95_tokens.toFixed(0)}, target{" "}
                {stats.chunk_sizes.target_tokens}.{" "}
                <strong className="text-warn">
                  {formatPercent(stats.chunk_sizes.below_min_tokens_percent)}
                </strong>{" "}
                of chunks fall below the configured minimum of{" "}
                {stats.chunk_sizes.min_chunk_tokens_config} tokens — a measured
                and reported limitation of the chunker, not an estimate.
              </p>
            </div>
          ) : null}
        </div>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <div>
          <h3 className="mb-1 text-sm font-medium">Licences</h3>
          <ul className="space-y-1 text-xs text-muted">
            {Object.entries(stats.licenses).map(([license, count]) => (
              <li key={license} className="flex justify-between gap-3">
                <span className="truncate">{license}</span>
                <span className="tabular-nums">{formatNumber(count)}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="mb-1 text-sm font-medium">Sources</h3>
          <ul className="space-y-1 text-xs text-muted">
            {Object.entries(stats.sources).map(([source, count]) => (
              <li key={source} className="flex justify-between gap-3">
                <span className="truncate">{source}</span>
                <span className="tabular-nums">{formatNumber(count)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Card>
  );
}

function DocumentDetailCard({ documentId }: { documentId: string }) {
  const [page, setPage] = useState(1);

  const document = useQuery({
    queryKey: ["document", documentId],
    queryFn: () => api.getDocument(documentId),
  });
  const chunks = useQuery({
    queryKey: ["document-chunks", documentId, page],
    queryFn: () => api.getDocumentChunks(documentId, { page, page_size: 10 }),
  });

  if (document.isLoading) {
    return (
      <Card>
        <Loading label="Loading document" />
      </Card>
    );
  }
  if (document.isError) {
    return <ErrorState error={document.error} onRetry={() => document.refetch()} />;
  }
  if (!document.data) return null;

  const detail = document.data.data;
  return (
    <Card
      title={detail.title}
      description={`${detail.document_id} · ${formatNumber(detail.chunk_count)} chunks`}
      actions={
        detail.source_url ? (
          <a
            href={detail.source_url}
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-1 text-sm text-accent underline"
          >
            Original source
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        ) : null
      }
    >
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Tier" value={tierLabel(detail.source_tier)} />
        <Stat label="Cancer type" value={detail.cancer_type ?? <NotAvailable />} />
        <Stat label="Licence" value={detail.license ?? <NotAvailable />} />
        <Stat label="Fetched" value={formatDateTime(detail.fetched_at)} />
      </dl>

      {(detail.sections ?? []).length ? (
        <div className="mt-4">
          <h3 className="text-sm font-medium">Sections ({(detail.sections ?? []).length})</h3>
          <ul className="mt-1 flex flex-wrap gap-1 text-xs">
            {(detail.sections ?? []).slice(0, 24).map((section) => (
              <li
                key={section}
                className="rounded border border-border bg-surface-2 px-1.5 py-0.5 text-muted"
              >
                {section}
              </li>
            ))}
            {(detail.sections ?? []).length > 24 ? (
              <li className="px-1.5 py-0.5 text-muted">
                and {(detail.sections ?? []).length - 24} more
              </li>
            ) : null}
          </ul>
        </div>
      ) : null}

      <div className="mt-4">
        <h3 className="text-sm font-medium">Chunks</h3>
        {chunks.isLoading ? (
          <Loading label="Loading chunks" />
        ) : chunks.isError ? (
          <ErrorState error={chunks.error} onRetry={() => chunks.refetch()} />
        ) : chunks.data ? (
          <>
            <ul className="mt-2 space-y-2">
              {chunks.data.data.items.map((chunk) => (
                <li
                  key={chunk.chunk_id}
                  className="rounded-md border border-border bg-surface-2 p-3"
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="text-sm font-medium">{chunk.section}</p>
                    <span className="text-xs text-muted">
                      {chunk.token_count ?? "?"} tokens ·{" "}
                      <code className="font-mono">{chunk.section_role}</code>
                    </span>
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-muted">
                    {chunk.text}
                  </p>
                  <code className="mt-1 block text-[0.7rem] text-muted">
                    {chunk.chunk_id}
                  </code>
                </li>
              ))}
            </ul>
            <Pagination meta={chunks.data.data.meta} onPage={setPage} />
          </>
        ) : null}
      </div>
    </Card>
  );
}
