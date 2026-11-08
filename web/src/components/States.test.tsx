import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Empty, ErrorState, Loading, NotAvailable } from "./States";
import { ApiError } from "../api/client";

/**
 * Loading, empty, error and missing-value states.
 *
 * The brief requires all four on every view, and `NotAvailable` carries a
 * specific promise: "if a field is missing show 'not available', never a
 * made-up default". A zero rendered where the API sent nothing is the
 * dangerous case - a reader cannot tell it apart from a measured zero.
 */

describe("Loading", () => {
  it("announces itself to assistive technology", () => {
    render(<Loading label="Running four retrieval methods" />);
    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status.textContent).toContain("Running four retrieval methods");
  });
});

describe("Empty", () => {
  it("says what would fill it", () => {
    render(<Empty title="No comparison yet" hint="Enter a question, or pick an example." />);
    expect(screen.getByText("No comparison yet")).toBeInTheDocument();
    expect(screen.getByText(/pick an example/i)).toBeInTheDocument();
  });

  it("renders without a hint", () => {
    render(<Empty title="No results" />);
    expect(screen.getByText("No results")).toBeInTheDocument();
  });
});

describe("NotAvailable", () => {
  it("says 'not available' rather than showing a number", () => {
    render(<NotAvailable />);
    const node = screen.getByText("not available");
    expect(node).toBeInTheDocument();
    expect(node.textContent).not.toMatch(/\d/);
  });

  it("explains why on hover", () => {
    render(<NotAvailable hint="Reranking disabled" />);
    expect(screen.getByTitle("Reranking disabled")).toBeInTheDocument();
  });
});

describe("ErrorState", () => {
  it("describes a 503 as busy rather than broken", () => {
    render(
      <ErrorState
        error={
          new ApiError(
            503,
            {
              error: "overloaded",
              message: "The service is at capacity.",
              request_id: "abc123",
              retry_after_seconds: 5,
            },
            "unused fallback",
          )
        }
      />,
    );
    expect(screen.getByRole("alert").textContent).toContain("busy or rate limited");
    expect(screen.getByText(/about 5 seconds/i)).toBeInTheDocument();
  });

  it("shows the request id so it can be quoted", () => {
    render(
      <ErrorState
        error={
          new ApiError(
            500,
            {
              error: "internal_error",
              message: "Something failed.",
              request_id: "deadbeefcafe",
            },
            "unused fallback",
          )
        }
      />,
    );
    expect(screen.getByText("deadbeefcafe")).toBeInTheDocument();
  });

  it("lists field-level validation details", () => {
    render(
      <ErrorState
        error={
          new ApiError(
            422,
            {
              error: "validation_error",
              message: "The request could not be processed as sent.",
              details: [{ field: "question", message: "too short" }],
            },
            "unused fallback",
          )
        }
      />,
    );
    expect(screen.getByText("question")).toBeInTheDocument();
    expect(screen.getByText(/too short/)).toBeInTheDocument();
  });

  it("handles a plain Error with no API envelope", () => {
    render(<ErrorState error={new Error("Network request failed")} />);
    expect(screen.getByText("Network request failed")).toBeInTheDocument();
    expect(screen.getByRole("alert").textContent).toContain("Request failed");
  });

  it("handles something that is not an Error at all", () => {
    render(<ErrorState error={"a string"} />);
    expect(screen.getByRole("alert").textContent).toContain("Something went wrong");
  });

  it("invents no cause for the failure", () => {
    render(<ErrorState error={new Error("boom")} />);
    const text = (screen.getByRole("alert").textContent ?? "").toLowerCase();
    // No speculation about the corpus, the model, or the reader's question.
    expect(text).not.toContain("try a different question");
    expect(text).not.toContain("the corpus");
  });

  it("retries when asked", async () => {
    const onRetry = vi.fn();
    render(<ErrorState error={new Error("boom")} onRetry={onRetry} />);
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("has no retry button when retrying is not possible", () => {
    render(<ErrorState error={new Error("boom")} />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
