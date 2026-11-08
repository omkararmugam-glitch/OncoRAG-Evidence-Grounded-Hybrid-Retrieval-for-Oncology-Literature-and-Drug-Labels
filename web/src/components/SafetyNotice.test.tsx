import { beforeEach, describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PrivacyFirstUseNotice, SafetyBanner, SafetyFooter } from "./SafetyNotice";

/**
 * The Part 4 safety and privacy copy.
 *
 * Two different promises are being checked, and they pull in opposite
 * directions, which is why they are separate components:
 *
 *   - the banner and footer must be impossible to turn off permanently;
 *   - the first-use privacy notice IS dismissible, because it is an
 *     instruction the reader acknowledges rather than a disclaimer about the
 *     output.
 */

describe("SafetyBanner", () => {
  it("states that it is not medical advice", () => {
    render(<SafetyBanner />);
    expect(screen.getByText(/not medical advice/i)).toBeInTheDocument();
  });

  it("says it is not a diagnostic or treatment-planning tool", () => {
    const { container } = render(<SafetyBanner />);
    const text = (container.textContent ?? "").toLowerCase();
    expect(text).toContain("diagnostic or treatment-planning");
    expect(text).toContain("no clinical");
  });

  it("is exposed to assistive technology as a note", () => {
    render(<SafetyBanner />);
    expect(screen.getByRole("note")).toBeInTheDocument();
  });

  it("offers no way to dismiss it", () => {
    render(<SafetyBanner />);
    // No button, no link, nothing to click. The notice is layout.
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });

  it("renders the same thing on a second mount", () => {
    const first = render(<SafetyBanner />).container.textContent;
    const second = render(<SafetyBanner />).container.textContent;
    expect(second).toBe(first);
  });
});

describe("SafetyFooter", () => {
  it("names what the corpus is, so the reader can judge the answer", () => {
    const { container } = render(<SafetyFooter />);
    const text = container.textContent ?? "";
    expect(text).toContain("NCI PDQ");
    expect(text).toContain("FDA drug labels");
    expect(text).toContain("ClinicalTrials.gov");
  });

  it("says trial eligibility is the study's rule, not an assessment of the reader", () => {
    const { container } = render(<SafetyFooter />);
    const text = (container.textContent ?? "").toLowerCase();
    expect(text).toContain("not an assessment of any reader");
  });

  it("says research findings are individual studies, not established practice", () => {
    const { container } = render(<SafetyFooter />);
    expect((container.textContent ?? "").toLowerCase()).toContain(
      "not established practice",
    );
  });

  it("repeats the privacy instruction permanently", () => {
    const { container } = render(<SafetyFooter />);
    expect(container.textContent).toContain(
      "Do not enter personal health information",
    );
  });

  it("uses no advice phrasing", () => {
    const { container } = render(<SafetyFooter />);
    const text = (container.textContent ?? "").toLowerCase();
    for (const banned of ["you should", "we recommend", "recommended treatment"]) {
      expect(text).not.toContain(banned);
    }
  });
});

describe("PrivacyFirstUseNotice", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("names what not to type", async () => {
    render(<PrivacyFirstUseNotice />);
    expect(
      await screen.findByText(/do not enter personal health information/i),
    ).toBeInTheDocument();
  });

  it("says what is stored by default", async () => {
    render(<PrivacyFirstUseNotice />);
    const notice = await screen.findByRole("note");
    expect(notice.textContent).toContain("one-way hash");
  });

  it("stays dismissed for this browser once acknowledged", async () => {
    const { unmount } = render(<PrivacyFirstUseNotice />);
    await userEvent.click(await screen.findByRole("button", { name: /i understand/i }));
    expect(screen.queryByRole("note")).toBeNull();

    unmount();
    render(<PrivacyFirstUseNotice />);
    // Nothing to find on a second visit.
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("shows itself when storage is unavailable rather than failing", async () => {
    // A private window, or blocked site data. The notice must still appear;
    // the alternative is a silently skipped privacy warning.
    const original = Object.getOwnPropertyDescriptor(window, "localStorage");
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      get() {
        throw new Error("blocked");
      },
    });
    try {
      render(<PrivacyFirstUseNotice />);
      expect(await screen.findByRole("note")).toBeInTheDocument();
    } finally {
      if (original) Object.defineProperty(window, "localStorage", original);
    }
  });
});
