import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import {
  CorrectionsPanel,
  FactorCoverageNotice,
  VerificationBadge,
} from "./Verification";
import type { components } from "../api/schema";

type Verification = components["schemas"]["Verification"];
type CorrectionRecord = components["schemas"]["CorrectionRecord"];
type FactorCoverage = components["schemas"]["FactorCoverageRef"];

/**
 * Part 5 invariant 4 at the screen: "Never silently edit or delete sentences.
 * Every correction is recorded on the answer object AND SHOWN TO THE READER."
 *
 * The badge is the part most likely to go wrong without anyone noticing,
 * because a wrong badge still looks like a badge. Two failures matter more
 * than the rest and each has a test below:
 *
 *   - `failed_not_withheld` reading as "Verified". That outcome means the
 *     checks found unsupported claims and the answer was shown anyway because
 *     withholding is off. Labelling it verified would turn the one honest
 *     signal into the opposite claim.
 *   - a REJECTED repair being hidden. A repair is rejected when it would have
 *     dropped a value the sources support; that row is the guard working and
 *     the most informative thing in the panel.
 */

const EMPTY: Verification = {
  outcome: "passed",
  rounds_used: 0,
  retrieval_used: false,
  llm_calls: 0,
  by_check: {},
  withheld_sections: [],
  protected_token_violations: [],
  corrections: [],
};

function correction(over: Partial<CorrectionRecord> = {}): CorrectionRecord {
  return {
    section: "Dosing",
    failed_check: "numeric",
    claim: "The starting dose is 15 mg.",
    repair: "regenerated",
    before_text: "The starting dose is 15 mg.",
    after_text: "The documentation states a starting dose of 10 mg.",
    detail: "no cited block contains 15 mg",
    succeeded: true,
    ...over,
  };
}

describe("VerificationBadge", () => {
  it("renders nothing when the response carries no verification", () => {
    const { container } = render(<VerificationBadge verification={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("labels a passing answer Verified", () => {
    render(<VerificationBadge verification={EMPTY} />);
    expect(screen.getByText("Verified")).toBeInTheDocument();
  });

  // The failure that would matter most: an answer shown despite failing its
  // checks must never carry the word that means the opposite.
  it("never labels failed_not_withheld as verified", () => {
    render(
      <VerificationBadge
        verification={{ ...EMPTY, outcome: "failed_not_withheld" }}
      />,
    );
    expect(screen.getByText("Not verified")).toBeInTheDocument();
    expect(screen.queryByText("Verified")).not.toBeInTheDocument();
  });

  it("distinguishes corrected from passed, rather than folding them together", () => {
    render(
      <VerificationBadge verification={{ ...EMPTY, outcome: "corrected" }} />,
    );
    expect(screen.getByText("Corrected")).toBeInTheDocument();
    expect(screen.queryByText("Verified")).not.toBeInTheDocument();
  });

  it("names partial withholding as its own outcome", () => {
    render(
      <VerificationBadge
        verification={{ ...EMPTY, outcome: "partially_withheld" }}
      />,
    );
    expect(screen.getByText("Partially withheld")).toBeInTheDocument();
  });

  // A spent budget is not a pass. This outcome exists so that an unchecked
  // answer is not quietly presented as a checked one.
  it("says an answer was not checked when the quota ran out", () => {
    render(
      <VerificationBadge
        verification={{ ...EMPTY, outcome: "skipped_no_quota" }}
      />,
    );
    expect(screen.getByText(/no quota/i)).toBeInTheDocument();
    expect(screen.queryByText("Verified")).not.toBeInTheDocument();
  });

  // Invariant 7: "A refusal is never 'corrected' into an answer."
  it("marks a refusal as not corrected", () => {
    render(
      <VerificationBadge
        verification={{ ...EMPTY, outcome: "skipped_refusal" }}
      />,
    );
    expect(screen.getByText(/not corrected/i)).toBeInTheDocument();
  });

  it("falls back to the raw outcome rather than inventing a label", () => {
    render(
      <VerificationBadge
        verification={{
          ...EMPTY,
          outcome: "something_new" as Verification["outcome"],
        }}
      />,
    );
    expect(screen.getByText("something_new")).toBeInTheDocument();
  });
});

describe("CorrectionsPanel", () => {
  it("renders nothing when no correction was made", () => {
    const { container } = render(<CorrectionsPanel verification={EMPTY} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("counts the corrections and opens to show the before and after text", async () => {
    const user = userEvent.setup();
    render(
      <CorrectionsPanel
        verification={{
          ...EMPTY,
          outcome: "corrected",
          rounds_used: 1,
          corrections: [correction()],
        }}
      />,
    );

    expect(screen.getByText(/Corrections made \(1\)/)).toBeInTheDocument();
    // Collapsed by default: the repaired answer is what the reader came for.
    expect(screen.queryByText(/no cited block contains/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Corrections made/ }));

    expect(screen.getByText("Before")).toBeInTheDocument();
    expect(screen.getByText("After")).toBeInTheDocument();
    // The claim and the before text are the same sentence here, so it appears
    // twice: once as what failed, once as what was replaced.
    expect(screen.getAllByText("The starting dose is 15 mg.")).toHaveLength(2);
    expect(
      screen.getByText("The documentation states a starting dose of 10 mg."),
    ).toBeInTheDocument();
    expect(screen.getByText(/no cited block contains 15 mg/)).toBeInTheDocument();
  });

  // The guard refusing to drop a supported value is the row a reviewer most
  // needs to see, so it is surfaced on the collapsed header too.
  it("surfaces a rejected repair without needing the panel opened", () => {
    render(
      <CorrectionsPanel
        verification={{
          ...EMPTY,
          outcome: "corrected",
          protected_token_violations: ["10 mg/mL"],
          corrections: [
            correction({ succeeded: false, detail: "rewrite dropped 10 mg/mL" }),
          ],
        }}
      />,
    );
    expect(screen.getByText("1 refused")).toBeInTheDocument();
  });

  it("marks the rejected row as refused when opened", async () => {
    const user = userEvent.setup();
    render(
      <CorrectionsPanel
        verification={{
          ...EMPTY,
          outcome: "corrected",
          corrections: [correction({ succeeded: false })],
        }}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Corrections made/ }));
    expect(screen.getByText("refused")).toBeInTheDocument();
  });

  it("names the withheld sections and says the passages are still shown", async () => {
    const user = userEvent.setup();
    render(
      <CorrectionsPanel
        verification={{
          ...EMPTY,
          outcome: "partially_withheld",
          rounds_used: 2,
          withheld_sections: ["Adverse reactions"],
          corrections: [correction({ repair: "withheld" })],
        }}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Corrections made/ }));
    expect(screen.getByText(/Adverse reactions/)).toBeInTheDocument();
    expect(screen.getByText(/passages for these are shown/)).toBeInTheDocument();
  });

  it("states the round budget so a reader can see the loop is bounded", async () => {
    const user = userEvent.setup();
    render(
      <CorrectionsPanel
        verification={{
          ...EMPTY,
          outcome: "corrected",
          rounds_used: 2,
          retrieval_used: true,
          corrections: [correction()],
        }}
      />,
    );
    await user.click(screen.getByRole("button", { name: /Corrections made/ }));
    expect(screen.getByText(/2 correction\s+rounds used of a\s+maximum of 2/))
      .toBeInTheDocument();
    expect(screen.getByText(/targeted re-retrieval/)).toBeInTheDocument();
  });

  it("tolerates a response whose optional lists are absent", async () => {
    const user = userEvent.setup();
    render(
      <CorrectionsPanel
        verification={
          {
            outcome: "corrected",
            corrections: [correction()],
          } as Verification
        }
      />,
    );
    await user.click(screen.getByRole("button", { name: /Corrections made/ }));
    expect(screen.getByText("Before")).toBeInTheDocument();
  });
});

describe("FactorCoverageNotice", () => {
  const COVERAGE: FactorCoverage = {
    named: ["BRAF V600E", "stage IV"],
    covered: ["stage IV"],
    still_missing: ["BRAF V600E"],
    retrievals: 1,
    fired: true,
    // The pipeline's real wording, from `_uncovered_note`.
    note: "The retrieved documentation contains nothing about BRAF V600E, so this answer does not address it.",
  };

  it("renders nothing when every named factor was covered", () => {
    const { container } = render(
      <FactorCoverageNotice
        coverage={{ ...COVERAGE, fired: false, still_missing: [] }}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("names the missing factor and gives the counts the prose cannot", () => {
    render(<FactorCoverageNotice coverage={COVERAGE} />);
    expect(screen.getByRole("note")).toBeInTheDocument();
    expect(screen.getByText(/nothing about BRAF V600E/)).toBeInTheDocument();
    expect(screen.getByText(/named 2 factors/)).toBeInTheDocument();
    expect(screen.getByText(/support 1/)).toBeInTheDocument();
  });

  // The guard's sentence is appended to the answer prose by the pipeline. If
  // this notice printed `note` as well, the reader would see the same sentence
  // twice and reasonably wonder which one the system meant.
  it("does not repeat the appended sentence verbatim", () => {
    render(<FactorCoverageNotice coverage={COVERAGE} />);
    expect(screen.queryAllByText(COVERAGE.note as string)).toHaveLength(0);
  });

  it("renders nothing without any coverage payload", () => {
    const { container } = render(<FactorCoverageNotice coverage={undefined} />);
    expect(container).toBeEmptyDOMElement();
  });
});
