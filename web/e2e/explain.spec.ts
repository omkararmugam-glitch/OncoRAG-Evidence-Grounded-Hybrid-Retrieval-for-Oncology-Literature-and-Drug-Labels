import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

import { ANSWER_RESPONSE, mockApi } from "./fixtures";

type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];

/**
 * The depth control, the term panel and the Reference tab.
 *
 * The API is stubbed with responses the real handlers produced
 * (`scripts/dump_e2e_fixtures.py`), so the shapes are the server's.
 */

async function expectNoAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page: page as unknown as AxePage })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const described = results.violations.map(
    (v) => `${v.id} (${v.impact}): ${v.help}\n    ` + v.nodes.map((n) => n.target.join(" ")).join("\n    "),
  );
  expect(described, described.join("\n")).toEqual([]);
}

// An answer whose first section mentions a glossary term, so a term can be clicked.
const WITH_TERM = {
  ...ANSWER_RESPONSE,
  answer_markdown: ANSWER_RESPONSE.answer_markdown.replace(
    "whether it should be given before or after surgery",
    "whether PD-1 treatment should be given before or after surgery",
  ),
};

async function ask(page: Page) {
  await page.goto("/");
  await page.getByLabel(/question/i).first().fill(ANSWER_RESPONSE.question);
  await page.getByRole("button", { name: /^ask$/i }).click();
  await expect(page.getByRole("heading", { name: /what the clinical reference states/i })).toBeVisible();
}

test.describe("depth control", () => {
  test("defaults to Small, then expands to Medium and Large below the unchanged answer", async ({ page }) => {
    await mockApi(page, { queryResponse: WITH_TERM });
    await ask(page);

    const control = page.getByTestId("depth-control").first();
    await expect(control.getByRole("radio", { name: /^Small/ })).toBeChecked();
    await expect(page.getByText(/more passages on this topic/i)).toHaveCount(0);

    const before = await page.locator(".answer-markdown").first().innerText();

    await control.locator("label", { hasText: /^Medium/ }).click();
    await expect(page.getByRole("heading", { name: /medium detail/i })).toBeVisible();
    await expect(page.getByText("Different types of treatment are available").first()).toBeVisible();
    await expectNoAxeViolations(page);

    await control.locator("label", { hasText: /^Large/ }).click();
    await expect(page.getByRole("heading", { name: /large detail/i })).toBeVisible();
    await expectNoAxeViolations(page);

    // The original text is exactly what it was.
    expect(await page.locator(".answer-markdown").first().innerText()).toBe(before);
  });

  test("the shortcut buttons open Medium and Large", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    await expect(page.getByRole("heading", { name: /medium detail/i })).toBeVisible();
    await page.getByRole("button", { name: /more technical detail/i }).first().click();
    await expect(page.getByRole("heading", { name: /large detail/i })).toBeVisible();
  });

  test("is operable by keyboard alone", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    const small = page.getByTestId("depth-control").first().getByRole("radio", { name: /^Small/ });
    await small.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("heading", { name: /medium detail/i })).toBeVisible();
  });

  test("a citation chip on a passage opens where it sits", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    const chip = page.getByRole("button", { name: /^\[1\] / }).last();
    await chip.click();
    await expect(chip).toHaveAttribute("aria-expanded", "true");
    await expect(page.getByText(/passage id:/i).first()).toBeVisible();
  });

  test("a verified summary appears above the passages, which stay", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    await page.getByRole("switch", { name: /plain-language summary/i }).check();
    await expect(page.getByLabel(/plain-language summary, checked against/i)).toBeVisible();
    await expect(page.getByText("Different types of treatment are available").first()).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("a 429 shows a retryable error and leaves the original answer", async ({ page }) => {
    await mockApi(page, { explainStatus: 429 });
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    await expect(page.getByRole("alert")).toContainText(/busy|rate limited/i);
    await expect(page.getByRole("heading", { name: /what the clinical reference states/i })).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("works at phone width without horizontal scrolling", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 });
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    await expect(page.getByRole("heading", { name: /medium detail/i })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await expectNoAxeViolations(page);
  });
});

test.describe("term panel", () => {
  test("a marked term opens the panel with its quoted definition, then Medium", async ({ page }) => {
    await mockApi(page, { queryResponse: WITH_TERM });
    await ask(page);
    await page.getByRole("button", { name: "Explain the term PD-1" }).click();
    const panel = page.getByRole("dialog", { name: /term explanation: pd-1/i });
    await expect(panel).toBeVisible();
    await expect(panel.getByText(/definition quoted from/i)).toBeVisible();
    await expectNoAxeViolations(page);

    await panel.locator("label", { hasText: /^Medium/ }).click();
    await expect(panel.getByRole("heading", { name: /medium detail/i })).toBeVisible();
    await expectNoAxeViolations(page);

    await page.keyboard.press("Escape");
    await expect(panel).toHaveCount(0);
  });
});

test.describe("reference tab", () => {
  test("is in the main navigation and opens, with the persistent notice", async ({ page }) => {
    await mockApi(page);
    await page.goto("/ask");
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: /^reference$/i }).click();
    await expect(page).toHaveURL(/\/reference/);
    await expect(page.getByText(/educational and research tool\. not medical advice/i)).toBeVisible();
    await page.goto("/reference/explain-more?depth=medium");
    await expect(page.getByRole("heading", { name: /small, medium and large/i }).first()).toBeVisible();
    await expect(page.getByText(/no definition available/i).first()).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("limitations state the three required limits", async ({ page }) => {
    await mockApi(page);
    await page.goto("/reference/limitations?depth=medium");
    await expect(page.getByText(/no independent expert review/i).first()).toBeVisible();
    const text = await page.locator("main").innerText();
    expect(text).toMatch(/no independent expert review/i);
    expect(text).toMatch(/presence, not context/i);
    expect(text).toMatch(/nearly inert/i);
    expect(text).not.toMatch(/\{\{/);
  });
});

