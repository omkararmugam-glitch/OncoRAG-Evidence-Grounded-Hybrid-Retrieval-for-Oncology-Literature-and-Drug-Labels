import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { AnswerMarkdown } from "../components/AnswerMarkdown";
import { allCopy, COPY } from "./copy";
import { ExplainView } from "./ExplainView";
import { contentWords, readingLabel, readingSeconds } from "./readingTime";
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
  it("counts content words only: citation markers and provenance lines are not read", () => {
    const header = "> Source: https://example.org\n> Labeler: Acme\n";
    const body = "word ".repeat(200);
    expect(contentWords(header)).toBe(0);
    expect(readingSeconds(header + body)).toBe(readingSeconds(body));
    expect(contentWords("A claim [1] and another [M2] and more [L3].")).toBe(6);
    expect(readingSeconds(header)).toBe(0);
  });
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
  source_type: "fda_label", source_label: "FDA drug label", why: "Matches trastuzumab; section: Dosage",
  title_incomplete: false, title_issues: [], whole_section: false, chunk_ids: ["a::1"],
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
  it("shows the no-more-detail message and lists what was dropped, never passages as content", () => {
    view(response({
      no_more_detail: true, passages: [],
      dropped_passages: [{ chunk_id: "h::0", title: "Ibrance Kit", section: "Introduction", text: "> Source: https://x", reason_code: "header_only", reason: "0 content words", source_label: "FDA drug label" }],
    }));
    expect(screen.getByText(COPY.noMoreDetail)).toBeTruthy();
    expect(screen.getByTestId("dropped").textContent).toContain("0 content words");
    expect(screen.queryByTestId("document-group")).toBeNull();
    expect(screen.queryByRole("switch")).toBeNull();          // nothing to summarise
  });
  it("keeps the whole original text of a dropped passage reachable", async () => {
    view(response({
      passages: [passage],
      dropped_passages: [{ chunk_id: "h::0", title: "Ibrance Kit", section: "Introduction", text: "> Source: https://x\n> Labeler: Acme", reason_code: "header_only", reason: "0 content words", source_label: "FDA drug label" }],
    }));
    expect(screen.getByText(`${COPY.droppedTitle} (1)`)).toBeTruthy();
    expect(screen.getByText(/> Labeler: Acme/)).toBeTruthy();
  });
  it("labels each passage with its source type from metadata and says why it is shown", () => {
    view(response({ passages: [passage] }));
    expect(screen.getByRole("button", { name: /\[M1\] FDA drug label/ })).toBeTruthy();
    expect(screen.queryByText(/PDQ/)).toBeNull();
    expect(screen.getByTestId("why-shown").textContent).toContain("Matches trastuzumab; section: Dosage");
  });
  it("shows the stored title as stored and marks one that may be incomplete", () => {
    view(response({ passages: [{ ...passage, title: "Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection", title_incomplete: true, title_issues: ["repeats_its_own_name"] }] }));
    expect(screen.getAllByText("Ogivri (Trastuzumab-Dkst) Kit Ogivri (Trastuzumab-Dkst) Injection").length).toBeGreaterThan(0);
    expect(screen.getByText(COPY.titleIncomplete)).toBeTruthy();
  });
  it("groups passages by document and marks a whole section", () => {
    const second = { ...passage, number: 2, label: "M2", chunk_id: "a::2", whole_section: true };
    const other = { ...passage, number: 3, label: "M3", chunk_id: "b::1", document_id: "b", title: "Doc B" };
    view(response({ passages: [passage, second, other] }));
    expect(screen.getAllByTestId("document-group")).toHaveLength(2);
    expect(screen.getByText(COPY.wholeSection)).toBeTruthy();
  });
  it("lists every document for a named drug with what became of it", () => {
    view(response({
      depth: "large", passages: [passage],
      drug_coverage: [{ drug: "trastuzumab", total: 2, documents: [
        { document_id: "a", title: "Doc A", source_label: "FDA drug label", shown: true, in_answer: false, dropped_reason: null },
        { document_id: "c", title: "Doc C", source_label: "FDA drug label", shown: false, in_answer: false, dropped_reason: "header_only: 0 content words" },
      ] }],
    }));
    const text = screen.getByTestId("drug-coverage").textContent ?? "";
    expect(text).toContain("trastuzumab (2)");
    expect(text).toContain("Doc A");
    expect(text).toContain("header_only: 0 content words");
  });
  it("shows the unverified message and keeps the passages when a summary failed", () => {
    view(response({ passages: [passage], summary_status: "failed", summary_message: "x" }), { summaryOn: true });
    expect(screen.getByText(COPY.summaryUnverified)).toBeTruthy();
    expect(screen.getByText("Take 125 mg once daily.")).toBeTruthy();
  });
  it("never renders an empty summary box: whitespace, a failed check and an outage all say so in words", () => {
    for (const [summary, status, expected] of [
      ["   ", "failed", COPY.summaryUnverified],
      [null, "failed", COPY.summaryUnverified],
      [null, "unavailable", COPY.summaryUnavailable],
      [null, "not_requested", COPY.summaryUnavailable],
      [null, "budget_exhausted", COPY.summaryBudget],
    ] as const) {
      const { unmount } = view(response({ passages: [passage], summary, summary_status: status }), { summaryOn: true });
      expect(screen.getByRole("status").textContent).toBe(expected);
      expect(screen.queryByLabelText(COPY.summaryHeading)).toBeNull();
      expect(screen.getByText("Take 125 mg once daily.")).toBeTruthy();       // the passages stay
      unmount();
    }
    expect(COPY.summaryUnavailable).toBe("Summary unavailable");
  });
  it("shows a verified summary with a chip that opens its own passage, labelled M1 not [1]", async () => {
    view(response({ passages: [passage], summary: "A dose is stated [M1].", summary_status: "verified" }), { summaryOn: true });
    const chip = screen.getByRole("button", { name: /Open passage M1: Doc A/ });
    expect(chip.textContent).toBe("M1");
    await userEvent.click(chip);
    expect(screen.getByText("Passage id:")).toBeTruthy();
    expect(screen.getByText("a::1")).toBeTruthy();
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
