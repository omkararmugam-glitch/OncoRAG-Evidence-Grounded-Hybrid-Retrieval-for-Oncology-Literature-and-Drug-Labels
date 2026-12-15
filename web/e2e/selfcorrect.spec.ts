import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

import { ANSWER_RESPONSE, mockApi } from "./fixtures";

type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];

const EVIDENCE: Record<string, string> = JSON.parse(
  readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "src", "reference", "evidence.json"), "utf-8"),
);

function ev(key: string): string {
  const value = EVIDENCE[key];
  if (!value) throw new Error(`evidence.json has no ${key}`);
  return value;
}

async function captureQueryBodies(page: Page): Promise<Array<Record<string, unknown>>> {
  const bodies: Array<Record<string, unknown>> = [];
  await page.route("**/api/v1/query", (route) => {
    bodies.push(route.request().postDataJSON());
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(ANSWER_RESPONSE) });
  });
  return bodies;
}

test.describe("Self-correct (experimental)", () => {
  test("is off by default and the request says so", async ({ page }) => {
    await mockApi(page);
    const bodies = await captureQueryBodies(page);
    await page.goto("/ask");
    const toggle = page.getByRole("checkbox", { name: /self-correct \(experimental\)/i });
    await expect(toggle).not.toBeChecked();
    await page.getByLabel("Your question").fill("What does the label state about dosing?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect.poll(() => bodies.length).toBe(1);
    expect(bodies[0]?.self_correct).toBe(false);
  });

  test("sends the flag only when the reader turns it on, and forgets it on the next visit", async ({ page }) => {
    await mockApi(page);
    const bodies = await captureQueryBodies(page);
    await page.goto("/ask");
    await page.getByRole("checkbox", { name: /self-correct \(experimental\)/i }).check();
    await page.getByLabel("Your question").fill("What does the label state about dosing?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect.poll(() => bodies.length).toBe(1);
    expect(bodies[0]?.self_correct).toBe(true);
    await page.reload();
    await expect(page.getByRole("checkbox", { name: /self-correct \(experimental\)/i })).not.toBeChecked();
  });

  test("states the measured evidence from the results files, and passes axe", async ({ page }) => {
    await mockApi(page);
    await page.goto("/ask");
    await page.getByText("What the measurements show").click();
    const help = page.locator("#self-correct-help");
    await expect(help).toContainText(ev("sc_heldout_withheld_before"));
    await expect(help).toContainText(ev("sc_heldout_withheld_after"));
    await expect(help).toContainText(ev("sc_design_withheld_before"));
    await expect(help).toContainText(ev("sc_design_meaning_changed"));
    await expect(help).toContainText("superseded");
    const results = await new AxeBuilder({ page: page as unknown as AxePage })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  });
});

test.describe("Text the API marks unverified is never shown as verified", () => {
  // `verified` and `unverified_reason` come from the server; the page only repeats them.
  const draft = (verified: boolean, reason: string | null, verification: Record<string, unknown> = {}) => ({
    ...(ANSWER_RESPONSE as unknown as Record<string, unknown>),
    self_correct_requested: true,
    verified,
    unverified_reason: reason,
    verification: { outcome: "corrected", corrections: [], ...verification },
  });
  const cases: [string, Record<string, unknown>][] = [
    ["no budget left to check", draft(false, "the correction loop ran out of model calls before the checks passed", { outcome: "skipped_no_quota" })],
    ["checks still failing", draft(false, "2 blocking check finding(s) remain on the text shown", { blocking: 2 })],
    ["cites a passage that is not shown", draft(false, "cites passage(s) [99] that are not shown")],
  ];
  for (const [name, body] of cases) {
    test(`labels the text an unverified draft: ${name}`, async ({ page }) => {
      await mockApi(page, { queryResponse: body });
      await page.goto("/ask");
      await page.getByLabel("Your question").fill("What does the label state about dosing?");
      await page.getByRole("button", { name: "Ask" }).click();
      const alert = page.getByRole("alert").filter({ hasText: "Unverified draft" });
      await expect(alert).toBeVisible();
      await expect(alert).toContainText(String(body.unverified_reason));
      await expect(page.getByText("Corrected", { exact: true })).toHaveCount(0);
      await expect(page.getByText("Verified", { exact: true })).toHaveCount(0);
    });
  }

  test("follows the API field, not its own reading of the text", async ({ page }) => {
    await mockApi(page, { queryResponse: draft(true, null, { outcome: "corrected", blocking: 3 }) });
    await page.goto("/ask");
    await page.getByLabel("Your question").fill("What does the label state about dosing?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect(page.getByText("Corrected", { exact: true })).toBeVisible();
    await expect(page.getByRole("alert").filter({ hasText: "Unverified draft" })).toHaveCount(0);
  });
});

test.describe("The local model", () => {
  test("is not offered unless the server allows experimental providers", async ({ page }) => {
    await mockApi(page);
    await page.goto("/ask");
    await expect(page.getByLabel("Answered by")).toBeVisible();
    await expect(page.getByLabel("Answered by").locator("option")).toHaveText(["Server default", "Gemini"]);
  });

  test("carries a warning as soon as it is chosen, and the page passes axe", async ({ page }) => {
    await mockApi(page, { experimental: true });
    await page.goto("/ask");
    await expect(page.getByText("Local model: not recommended", { exact: true })).toHaveCount(0);
    await page.getByLabel("Answered by").selectOption("ollama");
    await expect(page.getByRole("alert").filter({ hasText: "Local model: not recommended" })).toBeVisible();
    const results = await new AxeBuilder({ page: page as unknown as AxePage }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  });
});

test.describe("Model provider", () => {
  test("is left to the server unless the reader picks one", async ({ page }) => {
    await mockApi(page, { experimental: true });
    const bodies = await captureQueryBodies(page);
    await page.goto("/ask");
    await page.getByLabel("Your question").fill("What does the label state about dosing?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect.poll(() => bodies.length).toBe(1);
    expect(bodies[0]?.provider).toBeUndefined();
    await page.getByLabel("Answered by").selectOption("ollama");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect.poll(() => bodies.length).toBe(2);
    expect(bodies[1]?.provider).toBe("ollama");
  });
});

test.describe("Advanced modes (experimental)", () => {
  test("classic is the default; a chosen mode is sent, its trace is shown, and the page passes axe", async ({ page }) => {
    await mockApi(page);
    const bodies: Array<Record<string, unknown>> = [];
    await page.route("**/api/v1/query", (route) => {
      bodies.push(route.request().postDataJSON());
      const traced = {
        ...ANSWER_RESPONSE,
        rag_mode: "agentic",
        mode_trace: {
          route: "single_fact",
          rule: "none of the above",
          llm_calls: 1,
          steps: [{ action: "search", reason: "first search", observation: "3 chunks" }],
          grades: [{ chunk_id: "clinical_reference/x::1", grade: "CORRECT", score: 4.2 }],
        },
      };
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(traced) });
    });
    await page.goto("/ask");
    const select = page.getByRole("combobox", { name: "Mode" });
    await expect(select).toHaveValue("classic");
    await select.selectOption("agentic");
    await expect(page.getByRole("checkbox", { name: /self-correct/i })).toBeDisabled();
    await page.getByLabel("Your question").fill("What does the label state about dosing?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect.poll(() => bodies.length).toBe(1);
    expect(bodies[0]).toMatchObject({ mode: "agentic", self_correct: false });
    await page.getByText("Chunk grades (1)").click();
    await expect(page.getByRole("cell", { name: "CORRECT" })).toBeVisible();
    const results = await new AxeBuilder({ page: page as unknown as AxePage })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  });
});
