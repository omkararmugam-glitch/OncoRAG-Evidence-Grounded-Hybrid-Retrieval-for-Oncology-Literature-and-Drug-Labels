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
const mentionTerm = (text: string) =>
  text.replace(
    "whether it should be given before or after surgery",
    "whether PD-1 treatment should be given before or after surgery",
  );
// The page shows answer_display_markdown when the API sends it, so both fields carry the term.
const WITH_TERM = {
  ...ANSWER_RESPONSE,
  answer_markdown: mentionTerm(ANSWER_RESPONSE.answer_markdown),
  answer_display_markdown: mentionTerm(
    (ANSWER_RESPONSE as { answer_display_markdown?: string }).answer_display_markdown ?? ANSWER_RESPONSE.answer_markdown,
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
    await expect(page.getByText(/first decision regarding systemic therapy/i).first()).toBeVisible();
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
    const chip = page.getByRole("button", { name: /^\[M1\] / }).last();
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


test.describe("namespaced citations and the tier badge", () => {
  test("an expansion chip is M1, the answer chip is [1], and neither opens the other", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /i don.t understand this/i }).first().click();
    await page.getByRole("switch", { name: /plain-language summary/i }).check();

    // The summary cites its passage as M1, never as a bare [1].
    const summaryChip = page.getByRole("button", { name: /open passage m1/i }).first();
    await expect(summaryChip).toBeVisible();
    await expect(page.getByLabel(/plain-language summary, checked against/i)).not.toContainText("[1]");

    await summaryChip.click();
    const passageChip = page.getByRole("button", { name: /^\[M1\] / }).first();
    await expect(passageChip).toHaveAttribute("aria-expanded", "true");
    // The answer's own source panel did NOT open.
    await expect(page.getByText(/^Source \[1\]/)).toHaveCount(0);

    // And the answer's [1] chip opens the answer's source, leaving M1 as it was.
    await page.getByRole("button", { name: /open cited source 1/i }).first().click();
    await expect(page.getByText(/Source \[1\]/).first()).toBeVisible();
    await expect(passageChip).toHaveAttribute("aria-expanded", "true");
    await expectNoAxeViolations(page);
  });

  test("a Large expansion labels its passages L1, L2", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await page.getByRole("button", { name: /more technical detail/i }).first().click();
    await expect(page.getByRole("button", { name: /^\[L1\] / }).first()).toBeVisible();
    await expect(page.getByRole("button", { name: /^\[M1\] / })).toHaveCount(0);
  });

  test("a one-tier answer shows the tier once per section with compact chips", async ({ page }) => {
    await mockApi(page);
    await ask(page);
    await expect(page.getByTestId("tier-badge").first()).toContainText(/clinical reference/i);
    const chipTexts = await page.locator(".answer-markdown button[aria-label^='Open cited source']").allTextContents();
    expect(chipTexts.length).toBeGreaterThan(0);
    for (const text of chipTexts) expect(text.trim()).toBe("↗");
  });

  test("an answer spanning tiers names the tier on each chip and shows no section badge", async ({ page }) => {
    const base = ANSWER_RESPONSE as unknown as { context_blocks: Record<string, unknown>[] };
    const twoTiers = {
      ...ANSWER_RESPONSE,
      context_blocks: [
        ...base.context_blocks,
        { ...base.context_blocks[0], number: 2, chunk_id: "patient_facing/x::0", source_tier: "patient_facing" },
      ],
    };
    await mockApi(page, { queryResponse: twoTiers });
    await ask(page);
    await expect(page.getByTestId("tier-badge")).toHaveCount(0);
    const chipTexts = await page.locator(".answer-markdown button[aria-label^='Open cited source']").allTextContents();
    expect(chipTexts.some((t) => /clinical reference|patient facing/i.test(t))).toBe(true);
  });
});
