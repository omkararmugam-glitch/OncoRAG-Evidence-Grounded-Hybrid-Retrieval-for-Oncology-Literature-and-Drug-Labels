import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";

import { HelpButton, HelpProvider } from "./HelpPanel";
import { definitionFor, findTerm, glossary } from "./glossary";

/**
 * The "?" panel.
 *
 * The degradation test is the important one: `AnswerMarkdown` carries a help
 * icon per citation, and its contract is that generated text renders
 * correctly even when the affordances around it do not. An optional icon that
 * could throw would break that, and did until a component test caught it.
 */

function wrap(ui: React.ReactNode) {
  return render(
    <MemoryRouter initialEntries={["/reference?depth=small"]}>
      <HelpProvider>{ui}</HelpProvider>
    </MemoryRouter>,
  );
}

describe("HelpButton", () => {
  it("renders nothing without a provider rather than throwing", () => {
    // No HelpProvider on purpose.
    const { container } = render(
      <MemoryRouter>
        <HelpButton term="citation" label="a citation" />
      </MemoryRouter>,
    );
    expect(container.querySelector("button")).toBeNull();
  });

  it("is labelled with what it will explain, not just 'help'", () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    expect(
      screen.getByRole("button", { name: /what does a citation mean/i }),
    ).toBeInTheDocument();
  });

  it("renders nothing when given neither a term nor a topic", () => {
    const { container } = wrap(<HelpButton label="nothing" />);
    expect(container.querySelector("button")).toBeNull();
  });
});

describe("the help panel", () => {
  it("opens with the glossary definition for the term", async () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    await userEvent.click(screen.getByRole("button"));

    const panel = screen.getByRole("dialog");
    expect(panel).toBeInTheDocument();
    const term = findTerm("citation");
    expect(term).toBeDefined();
    // The exact text the glossary holds for this depth.
    const expected = definitionFor(term!, "small").slice(0, 40);
    expect(panel.textContent).toContain(expected);
  });

  it("shows the depth the reader is on", async () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    await userEvent.click(screen.getByRole("button"));
    expect(screen.getByRole("dialog").textContent).toMatch(/Small/);
  });

  it("closes on Escape", async () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    await userEvent.click(screen.getByRole("button"));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes with the close button", async () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    await userEvent.click(screen.getByRole("button"));
    await userEvent.click(screen.getByRole("button", { name: /close explanation/i }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("navigates between related terms without closing", async () => {
    wrap(<HelpButton term="citation" label="a citation" />);
    await userEvent.click(screen.getByRole("button"));

    const term = findTerm("citation");
    const related = (term?.related ?? []).map((id) => findTerm(id)?.term).filter(Boolean);
    expect(related.length).toBeGreaterThan(0);

    const first = related[0] as string;
    await userEvent.click(screen.getByRole("button", { name: first }));
    expect(screen.getByRole("dialog").textContent).toContain(first);
  });

  it("says so when a term is missing instead of showing an empty panel", async () => {
    wrap(<HelpButton term="no-such-term" label="something" />);
    await userEvent.click(screen.getByRole("button"));
    expect(screen.getByRole("dialog").textContent).toMatch(
      /no explanation is available/i,
    );
  });
});

describe("the glossary module", () => {
  it("carries every term the UI annotates", () => {
    const ids = new Set(glossary.map((term) => term.id));
    for (const required of [
      "citation",
      "gate-only-refusal",
      "end-to-end-refusal",
      "tier-heading",
      "dense-retrieval",
      "bm25",
      "rrf",
      "reranker",
      "confidence-interval",
      "synthetic-questions",
    ]) {
      expect(ids.has(required), `glossary is missing ${required}`).toBe(true);
    }
  });

  it("falls back downwards when a depth is absent", () => {
    const term = glossary.find((item) => !item.large && !item.medium);
    if (!term) return; // every term has all three; nothing to assert
    expect(definitionFor(term, "large")).toBe(term.short);
  });

  it("has no term whose short definition is empty", () => {
    for (const term of glossary) {
      expect(term.short.trim().length, `${term.id} has an empty definition`)
        .toBeGreaterThan(10);
    }
  });
});
