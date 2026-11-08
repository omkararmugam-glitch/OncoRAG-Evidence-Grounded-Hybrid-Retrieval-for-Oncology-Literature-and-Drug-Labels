import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnswerMarkdown } from "./AnswerMarkdown";
import type { ContextBlockRef } from "../api/client";

/**
 * Invariant 2 at the last possible point: the component that puts generated
 * text on screen.
 *
 * These tests are mostly about what must still be there AFTER rendering. A
 * component that quietly dropped a trailing disclaimer, renumbered a
 * citation, or collapsed a tier heading would look perfectly fine in a
 * screenshot - which is exactly why it needs a test rather than a review.
 */

const BLOCKS: ContextBlockRef[] = [
  {
    number: 1,
    chunk_id: "clinical_reference/doc::0",
    document_id: "clinical_reference/doc",
    title: "Breast Cancer Treatment (PDQ) - Health Professional Version",
    section: "Systemic Therapy",
    source_tier: "clinical_reference",
    source_url: "https://example.org/a",
    text: "The documentation states an indication.",
    score: 8.1,
    retrieved_by_sub_questions: [],
  },
  {
    number: 2,
    chunk_id: "patient_facing/doc::0",
    document_id: "patient_facing/doc",
    title: "Breast Cancer Treatment (PDQ) - Patient Version",
    section: "Treatment Option Overview",
    source_tier: "patient_facing",
    source_url: "https://example.org/b",
    text: "A plain-language description.",
    score: 7.4,
    retrieved_by_sub_questions: [],
  },
];

const ANSWER = [
  "## What the Clinical Reference States",
  "",
  "The documentation describes systemic therapy options [1].",
  "",
  "## What Patient-Facing Material Says",
  "",
  "Plain-language material describes the same options [2].",
  "",
  "This describes documented treatment approaches, not a recommendation.",
  "Cancer treatment decisions require an oncologist's evaluation of the",
  "complete clinical picture, which this system does not have access to.",
].join("\n");

describe("AnswerMarkdown", () => {
  it("renders every tier heading in the order the pipeline produced them", () => {
    render(<AnswerMarkdown markdown={ANSWER} blocks={BLOCKS} />);
    const headings = screen.getAllByRole("heading").map((h) => h.textContent);
    expect(headings).toEqual([
      "What the Clinical Reference States",
      "What Patient-Facing Material Says",
    ]);
  });

  it("keeps the enforced closing lines", () => {
    const { container } = render(<AnswerMarkdown markdown={ANSWER} blocks={BLOCKS} />);
    const text = container.textContent ?? "";
    expect(text).toContain("not a recommendation");
    expect(text).toContain("require an oncologist");
    expect(text).toContain("does not have access to");
  });

  it("keeps the citation marker itself, not only the chip", () => {
    const { container } = render(<AnswerMarkdown markdown={ANSWER} blocks={BLOCKS} />);
    const text = container.textContent ?? "";
    // The marker survives. If the chip replaced it, the answer would no
    // longer read as the model wrote it when the chip fails to render.
    expect(text).toContain("[1]");
    expect(text).toContain("[2]");
  });

  it("does not renumber citations", () => {
    render(<AnswerMarkdown markdown="Only block two is cited [2]." blocks={BLOCKS} />);
    expect(screen.getByText(/\[2\]/)).toBeInTheDocument();
    expect(screen.queryByText(/\[1\]/)).not.toBeInTheDocument();
  });

  it("calls back with the block number the reader clicked", async () => {
    const onCitationClick = vi.fn();
    render(
      <AnswerMarkdown
        markdown="A sentence [2]."
        blocks={BLOCKS}
        onCitationClick={onCitationClick}
      />,
    );
    const chip = screen.getByRole("button", { name: /source 2/i });
    await userEvent.click(chip);
    expect(onCitationClick).toHaveBeenCalledWith(2);
  });

  it("renders a refusal verbatim and adds nothing to it", () => {
    const refusal =
      "The available documentation does not contain enough information to " +
      "answer this question.\n\nThe retrieval stage ran normally, but the " +
      "best passage it found scored -4.21, below the configured relevance " +
      "threshold of -3.00.";
    const { container } = render(<AnswerMarkdown markdown={refusal} blocks={[]} />);
    const text = (container.textContent ?? "").replace(/\s+/g, " ").trim();
    expect(text).toBe(refusal.replace(/\s+/g, " ").trim());
  });

  it("does not execute raw HTML in generated text", () => {
    // react-markdown escapes HTML by default and `rehype-raw` is deliberately
    // not installed. This test is what would fail if someone added it.
    const { container } = render(
      <AnswerMarkdown
        markdown={'A sentence.\n\n<img src="x" onerror="window.__x=1">'}
        blocks={[]}
      />,
    );
    expect(container.querySelector("img")).toBeNull();
    expect((container.textContent ?? "")).toContain("onerror");
  });

  it("renders without blocks at all", () => {
    // Retrieval-only mode and some refusals have no numbered context.
    const { container } = render(<AnswerMarkdown markdown="Plain text." />);
    expect(container.textContent).toContain("Plain text.");
  });

  it("leaves an unresolvable citation marker in place", () => {
    // An invalid citation is reported separately as a defect; the text is
    // still shown exactly as produced rather than being silently cleaned.
    const { container } = render(
      <AnswerMarkdown markdown="A claim [9]." blocks={BLOCKS} />,
    );
    expect(container.textContent).toContain("[9]");
    expect(screen.queryByRole("button", { name: /source 9/i })).toBeNull();
  });
});
