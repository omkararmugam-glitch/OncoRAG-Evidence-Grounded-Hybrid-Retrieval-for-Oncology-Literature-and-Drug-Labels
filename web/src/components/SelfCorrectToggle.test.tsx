import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import evidence from "../reference/evidence.json";
import { SelfCorrectToggle } from "./SelfCorrectToggle";

const f = evidence as Record<string, string>;

describe("SelfCorrectToggle", () => {
  it("renders unchecked when told it is off, and reports a change", () => {
    const onChange = vi.fn();
    render(<SelfCorrectToggle checked={false} onChange={onChange} />);
    const box = screen.getByRole("checkbox", { name: /self-correct \(experimental\)/i });
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    expect(onChange).toHaveBeenCalledWith(true);
  });

  it("quotes only figures that come from the evidence file, each labelled with its run", () => {
    render(<SelfCorrectToggle checked={false} onChange={() => {}} />);
    const text = document.body.textContent ?? "";
    for (const key of [
      "sc_heldout_withheld_before",
      "sc_heldout_withheld_after",
      "sc_heldout_false_correction",
      "sc_design_withheld_before",
      "sc_design_withheld_after",
      "sc_design_meaning_changed",
    ]) {
      expect(f[key], key).toBeTruthy();
      expect(text).toContain(f[key]);
    }
    expect(text).toMatch(/superseded/);
    expect(text).toMatch(/off by default/i);
  });

  it("does not claim the loop is better or safe", () => {
    render(<SelfCorrectToggle checked={false} onChange={() => {}} />);
    expect(document.body.textContent ?? "").not.toMatch(/\b(better|best|safe|outperforms|state of the art)\b/i);
  });
});
