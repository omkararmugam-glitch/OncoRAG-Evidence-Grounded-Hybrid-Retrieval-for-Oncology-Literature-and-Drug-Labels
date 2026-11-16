import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { AnswerMarkdown } from "../components/AnswerMarkdown";
import { allCopy, COPY } from "./copy";
import { ExplainView } from "./ExplainView";
import { readingLabel, readingSeconds } from "./readingTime";
import { splitSections } from "./sections";
import { markTerms, TermContext } from "./TermPanel";
import type { ExplainResponse, GlossaryTerm } from "../api/client";

const BANNED = [
  "you should", "you must", "we recommend", "i recommend", "recommended treatment",
  "best treatment", "your best option", "you qualify", "you may be eligible",
  "is accurate", "is reliable", "clinically validated", "medically reviewed", "diagnose",
];
const FOLDERS = [
  "wikipedia_general", "patient_facing", "clinical_reference", "clinical_trials",
  "research_literature", "general_medical_v1", "legal_v1",
];

describe("copy", () => {
  it("contains no banned phrasing", () => {
    for (const text of allCopy()) {
      const lowered = text.toLowerCase();
      for (const phrase of BANNED) expect(lowered, `"${text}"`).not.toContain(phrase);
    }
  });
  it("never names a tier folder", () => {
    for (const text of allCopy()) for (const f of FOLDERS) expect(text).not.toContain(f);
  });
  it("has the wording the brief fixes", () => {
    expect(COPY.noMoreDetail).toBe("The documentation does not contain more detail on this topic");
    expect(COPY.summaryUnverified).toBe("This summary could not be verified against the documentation");
  });
});

describe("sections", () => {
  const answer =
    "Intro line.\n\n## Clinical Reference\nA claim [1]. Another.\n\n## Patient Information\nPlain text [2].\n\n## Sources\n- [1] A\n\nClosing line.";
  it("reassembles byte for byte, so the original answer is never altered", () => {
    expect(splitSections(answer).map((s) => s.markdown).join("")).toBe(answer);
  });
  it("offers the control for claim sections only", () => {
    const flags = splitSections(answer).map((s) => [s.heading, s.expandable]);
    expect(flags).toEqual([[null, false], ["Clinical Reference", true], ["Patient Information", true], ["Sources", false]]);
  });
});

describe("reading time", () => {
  it("never invents a value", () => {
    expect(readingSeconds("")).toBe(0);
    expect(readingLabel(0)).toBeNull();
    expect(readingLabel(readingSeconds("word ".repeat(400)))).toBe("about 2 min");
  });
});

const terms = [
  { id: "pd-1", term: "PD-1", kind: "x", status: "defined" },
  { id: "stage-ii", term: "Stage II", kind: "stage", status: "no_definition_available" },
] as unknown as GlossaryTerm[];

describe("marked terms", () => {
  it("keeps the visible text identical and opens the panel on click", async () => {
    const open = vi.fn();
    const text = "PD-1 blockade in Stage II disease, then PD-1 again.";
    render(
      <TermContext.Provider value={{ terms, open }}>
        <AnswerMarkdown markdown={text} />
      </TermContext.Provider>,
    );
    expect(document.querySelector(".answer-markdown")!.textContent).toBe(text);
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual(["PD-1", "Stage II"]);   // first occurrence only
    await userEvent.click(screen.getByRole("button", { name: "Explain the term PD-1" }));
    expect(open).toHaveBeenCalledWith("PD-1");
  });
  it("marks nothing when there is no glossary", () => {
    render(<AnswerMarkdown markdown="PD-1 and Stage II." />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
  it("does not match inside a longer word", () => {
    const out = markTerms("PD-12 and xPD-1", terms, () => undefined) as unknown[];
    expect(out.every((n) => typeof n === "string")).toBe(true);
  });
});

function response(over: Partial<ExplainResponse>): ExplainResponse {
  return {
    depth: "medium", passages: [], summary: null, summary_status: "not_requested", summary_message: null,
    verifier: { outcome: "not_run", failed_checks: [] }, withheld_passages: [], withheld_note: null,
    no_more_detail: false, message: null, mode: "full", index_version: "v", reading_seconds: 30,
    llm_calls: 0, cached: false, request_id: "r", generated_at: "2026-01-01T00:00:00Z", ...over,
  } as ExplainResponse;
}
const passage = {
  number: 1, label: "M1", chunk_id: "a::1", document_id: "a", title: "Doc A", section: "Dosage",
  text: "Take 125 mg once daily.", tier: "clinical reference", url: null, license: null, reading_seconds: 5,
};
function view(data: ExplainResponse | undefined, extra: Partial<Parameters<typeof ExplainView>[0]> = {}) {
  const client = new QueryClient();
  return render(
    <QueryClientProvider client={client}>
      <ExplainView data={data} isLoading={false} error={null} onRetry={() => undefined} summaryOn={false}
        onSummaryChange={() => undefined} summaryLoading={false} depthHeading="Medium" {...extra} />
    </QueryClientProvider>,
  );
}

describe("ExplainView states", () => {
  it("shows passages verbatim and says not available for a missing link and licence", () => {
    view(response({ passages: [passage] }));
    expect(screen.getByText("Take 125 mg once daily.")).toBeTruthy();
    expect(screen.getByText(COPY.sourceLinkMissing)).toBeTruthy();
    expect(screen.getByText(COPY.licenseMissing)).toBeTruthy();
  });
  it("shows the no-more-detail message with the closest passages", () => {
    view(response({ no_more_detail: true, passages: [passage] }));
    expect(screen.getByText(COPY.noMoreDetail)).toBeTruthy();
    expect(screen.getByText(COPY.closestPassages)).toBeTruthy();
  });
  it("shows the unverified message and keeps the passages when a summary failed", () => {
    view(response({ passages: [passage], summary_status: "failed", summary_message: "x" }), { summaryOn: true });
    expect(screen.getByText(COPY.summaryUnverified)).toBeTruthy();
    expect(screen.getByText("Take 125 mg once daily.")).toBeTruthy();
  });
  it("disables the summary in retrieval-only mode", () => {
    view(response({ passages: [passage], mode: "retrieval_only" }));
    expect((screen.getByRole("switch") as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText(COPY.retrievalOnlyNotice)).toBeTruthy();
  });
  it("lists withheld passages in a separate note", () => {
    view(response({ passages: [passage], withheld_passages: [{ chunk_id: "n", title: "Neg", section: "S", reason: "describes HER2-negative" }] }));
    expect(screen.getByText(/Passages not shown/)).toBeTruthy();
  });
  it("shows a loading and an error state", () => {
    view(undefined, { isLoading: true });
    expect(screen.getByRole("status")).toBeTruthy();
  });
  it("shows an error state with a retry", () => {
    view(undefined, { error: new Error("boom") });
    expect(screen.getByRole("alert")).toBeTruthy();
  });
});
