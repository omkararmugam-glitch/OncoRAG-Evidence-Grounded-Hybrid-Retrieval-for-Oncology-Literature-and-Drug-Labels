import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ModeSelect, ModeTracePanel } from "./ModeTrace";

describe("ModeSelect", () => {
  it("offers classic plus the four experimental modes and reports a change", () => {
    const onChange = vi.fn();
    render(<ModeSelect value="classic" onChange={onChange} />);
    expect(screen.getAllByRole("option")).toHaveLength(5);
    expect(screen.getByRole("combobox", { name: "Mode" })).toHaveValue("classic");
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "agentic" } });
    expect(onChange).toHaveBeenCalledWith("agentic");
  });
});

describe("ModeTracePanel", () => {
  it("renders nothing for classic", () => {
    const { container } = render(<ModeTracePanel mode="classic" trace={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the route, rewrites, steps and grades", () => {
    render(
      <ModeTracePanel
        mode="agentic"
        trace={{
          route: "single_fact",
          rule: "none of the above",
          llm_calls: 1,
          rewrites: [{ from: "CML", to: "CML (chronic myeloid leukemia)" }],
          steps: [{ action: "search", reason: "first search", observation: "3 chunks" }],
          grades: [{ chunk_id: "a::1", grade: "CORRECT", score: 4.2 }],
        }}
      />,
    );
    expect(screen.getByText(/single_fact/)).toBeInTheDocument();
    expect(screen.getByText("CML (chronic myeloid leukemia)")).toBeInTheDocument();
    expect(screen.getByText("search")).toBeInTheDocument();
    expect(screen.getByText("CORRECT")).toBeInTheDocument();
  });
});
