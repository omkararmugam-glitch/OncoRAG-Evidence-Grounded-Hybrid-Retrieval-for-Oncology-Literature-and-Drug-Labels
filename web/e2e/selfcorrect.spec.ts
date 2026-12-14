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

test.describe("Model provider", () => {
  test("is left to the server unless the reader picks one", async ({ page }) => {
    await mockApi(page);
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
