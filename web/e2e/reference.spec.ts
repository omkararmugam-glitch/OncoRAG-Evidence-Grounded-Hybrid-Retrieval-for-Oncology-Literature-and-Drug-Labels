import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

import { mockApi } from "./fixtures";

type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];

/**
 * The Reference area: depth switching, the "?" panel, search, the tour, and
 * accessibility on every page.
 *
 * The content is built into the bundle by `scripts/build_reference.py`, so
 * these specs need no API for the reference itself - but the shell calls
 * `/readyz`, so the fixtures are still installed.
 */

async function expectNoAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page: page as unknown as AxePage })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const described = results.violations.map(
    (violation) =>
      `${violation.id} (${violation.impact}): ${violation.help}\n    ` +
      violation.nodes.map((node) => node.target.join(" ")).join("\n    "),
  );
  expect(described, described.join("\n")).toEqual([]);
}

/** Wait for the on-demand reference payload to arrive. */
async function openReference(page: Page, path = "/reference") {
  await page.goto(path);
  await expect(page.getByRole("radiogroup", { name: /reading depth/i })).toBeVisible();
}

test.describe("the reference area", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("is reachable from the main navigation", async ({ page }) => {
    await page.goto("/ask");
    await page.getByRole("link", { name: /^reference$/i }).click();
    await expect(page).toHaveURL(/\/reference/);
    await expect(page.getByRole("radiogroup", { name: /reading depth/i })).toBeVisible();
  });

  test("defaults to Small and puts the depth in the URL", async ({ page }) => {
    await openReference(page);
    // The depth is written into the URL even when the reader did not choose
    // it, so every link is shareable at the depth being read.
    await expect(page).toHaveURL(/depth=small/);
    await expect(page.getByRole("radio", { name: "Small" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
  });

  test("switching depth updates the URL and the content", async ({ page }) => {
    await openReference(page, "/reference/refusals");
    const small = await page.locator("article").textContent();

    await page.getByRole("radio", { name: "Medium" }).click();
    await expect(page).toHaveURL(/depth=medium/);
    await expect(page.getByRole("radio", { name: "Medium" })).toHaveAttribute(
      "aria-checked",
      "true",
    );

    const medium = await page.locator("article").textContent();
    expect(medium).not.toEqual(small);
    // Medium is the task-oriented depth, so it carries the confusions list.
    expect(medium?.toLowerCase()).toContain("common confusions");
  });

  test("a shared link opens at the sender's depth, not the reader's", async ({
    page,
  }) => {
    // Set a stored preference of Large, then follow a ?depth=small link.
    await openReference(page, "/reference/tiers");
    await page.getByRole("radio", { name: "Large" }).click();
    await expect(page).toHaveURL(/depth=large/);

    await page.goto("/reference/tiers?depth=small");
    await expect(page.getByRole("radio", { name: "Small" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
  });

  test("the depth choice persists across a visit", async ({ page }) => {
    await openReference(page);
    await page.getByRole("radio", { name: "Medium" }).click();
    await expect(page).toHaveURL(/depth=medium/);

    // Navigate away and back with no depth in the URL.
    await page.goto("/ask");
    await page.goto("/reference");
    await expect(page.getByRole("radio", { name: "Medium" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
  });

  test("every topic at a depth is listed and opens", async ({ page }) => {
    await openReference(page);
    const links = page.getByRole("navigation", { name: /reference topics/i }).getByRole("link");
    const count = await links.count();
    expect(count).toBeGreaterThanOrEqual(14);

    // Open the first three; each must render an article with a heading.
    for (let index = 0; index < Math.min(3, count); index += 1) {
      await links.nth(index).click();
      await expect(page.locator("article h1")).toBeVisible();
      await page.goBack();
    }
  });

  test("each depth links to the next one", async ({ page }) => {
    await openReference(page, "/reference/citations?depth=small");
    const readMore = page.getByRole("link", { name: /read more/i });
    await expect(readMore).toBeVisible();
    await readMore.click();
    await expect(page).toHaveURL(/depth=medium/);
    await expect(page.getByRole("link", { name: /read more/i })).toBeVisible();
  });

  test("the Large depth has topics the other depths do not", async ({ page }) => {
    await openReference(page, "/reference?depth=large");
    const nav = page.getByRole("navigation", { name: /reference topics/i });
    for (const topic of ["Reciprocal Rank Fusion", "Configuration reference"]) {
      await expect(nav.getByRole("link", { name: new RegExp(topic, "i") })).toBeVisible();
    }
    await expect(nav.getByText("technical").first()).toBeVisible();
  });

  test("shows where each figure on a page came from", async ({ page }) => {
    await openReference(page, "/reference/evaluation?depth=large");
    await expect(
      page.getByText(/where the figures on this page came from/i),
    ).toBeVisible();
    // Placeholder expressions, not prose - the provenance a reader can check.
    await expect(page.getByText(/eval\.recall_at_5/).first()).toBeVisible();
  });

  test("no page shows an unresolved placeholder", async ({ page }) => {
    for (const topic of ["what-this-is", "refusals", "evaluation", "limitations"]) {
      for (const depth of ["small", "medium", "large"]) {
        await openReference(page, `/reference/${topic}?depth=${depth}`);
        const text = (await page.locator("article").textContent()) ?? "";
        expect(text, `${topic}.${depth} shows a raw placeholder`).not.toMatch(/\{\{/);
      }
    }
  });

  test("an unknown topic says so rather than rendering blank", async ({ page }) => {
    await openReference(page, "/reference/no-such-topic");
    await expect(page.getByText(/no such reference topic/i)).toBeVisible();
  });
});

test.describe("the ? panel", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("opens from a citation chip on an answer", async ({ page }) => {
    await page.goto("/ask");
    await page.getByLabel(/question/i).first().fill("What treatment options exist?");
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByRole("heading", { name: /what the clinical reference states/i }),
    ).toBeVisible();

    await page.getByRole("button", { name: /what does a citation mean/i }).first().click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toBeVisible();
    await expect(panel).toContainText(/bracketed number/i);
  });

  test("explains which refusal layer declined", async ({ page }) => {
    const { REFUSAL_RESPONSE } = await import("./fixtures");
    await mockApi(page, { queryResponse: REFUSAL_RESPONSE });
    await page.goto("/ask");
    await page.getByLabel(/question/i).first().fill("Something out of scope?");
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(page.getByText(/declined to answer/i)).toBeVisible();

    await page.getByRole("button", { name: /what does a gate refusal mean/i }).click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toBeVisible();
    // The panel must draw the distinction, not just define "refusal".
    await expect(panel).toContainText(/before the language model/i);
  });

  test("shows the definition at the depth the reader chose", async ({ page }) => {
    // Clicked, not navigated: arriving via a `?depth=` link deliberately does
    // NOT overwrite the reader's stored preference, because a shared link
    // should not reconfigure the recipient. Only an explicit choice persists.
    await openReference(page, "/reference");
    await page.getByRole("radio", { name: "Large" }).click();
    await expect(page).toHaveURL(/depth=large/);

    await page.goto("/ask");
    await page.getByLabel(/question/i).first().fill("What treatment options exist?");
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByRole("heading", { name: /what the clinical reference states/i }),
    ).toBeVisible();

    await page.getByRole("button", { name: /what does a citation mean/i }).first().click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toContainText(/Large/);
    // The Large note names the implementation; the Small one does not.
    await expect(panel).toContainText(/citations\.py/i);
  });

  test("closes with Escape", async ({ page }) => {
    await openReference(page, "/reference/refusals?depth=medium");
    // Any heading's help button; the reference page annotates its own
    // sections. The confidence-interval icon lives on the Evaluation
    // dashboard, which the next test covers.
    await page.locator(".reference-prose h2 button[aria-label^='What does']").first().click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(panel).not.toBeVisible();
  });

  test("the confidence-interval icon on the Evaluation page opens its entry", async ({
    page,
  }) => {
    await page.goto("/evaluation");
    const help = page.getByRole("button", {
      name: /what does a 95% confidence interval mean/i,
    });
    if ((await help.count()) === 0) {
      // The column only renders for a run that records intervals.
      test.skip(true, "no interval column on this run");
    }
    await help.first().click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toBeVisible();
    await expect(panel).toContainText(/how much it could move|interval/i);
  });

  test("links on to the fuller topic", async ({ page }) => {
    await openReference(page, "/reference/refusals?depth=medium");
    await page
      .getByRole("button", { name: /what does .* mean/i })
      .first()
      .click();
    const panel = page.getByRole("dialog", { name: /explanation/i });
    await expect(panel).toBeVisible();
    const readMore = panel.getByRole("link").first();
    if (await readMore.count()) {
      await readMore.click();
      await expect(page).toHaveURL(/\/reference\//);
    }
  });
});

test.describe("reference search", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("finds a topic and shows the depth of each result", async ({ page }) => {
    await openReference(page);
    await page.getByLabel(/search the reference/i).fill("refusal");

    const results = page.getByRole("listbox", { name: /search results/i });
    await expect(results).toBeVisible();
    await expect(results.getByRole("option").first()).toBeVisible();
    // Every result carries its depth, so a reader is never sent to a depth
    // they did not choose without being told.
    await expect(results.getByText(/^(Small|Medium|Large)$/).first()).toBeVisible();
  });

  test("finds a glossary term", async ({ page }) => {
    await openReference(page);
    await page.getByLabel(/search the reference/i).fill("reciprocal");
    const results = page.getByRole("listbox", { name: /search results/i });
    await expect(results.getByRole("option").first()).toBeVisible();
  });

  test("a result navigates to the section it names", async ({ page }) => {
    await openReference(page);
    await page.getByLabel(/search the reference/i).fill("tier");
    const results = page.getByRole("listbox", { name: /search results/i });
    await results.getByRole("option").first().click();
    await expect(page).toHaveURL(/\/reference\/[a-z-]+\?depth=/);
    await expect(page.locator("article h1")).toBeVisible();
  });

  test("says so when nothing matches", async ({ page }) => {
    await openReference(page);
    await page.getByLabel(/search the reference/i).fill("zzzqqqnothing");
    await expect(page.getByText(/no matches/i)).toBeVisible();
  });
});

test.describe("the tour", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("is offered, runs in six steps or fewer, and can be completed", async ({
    page,
  }) => {
    await openReference(page);
    await expect(page.getByText(/first time here/i)).toBeVisible();
    await page.getByRole("button", { name: /start the tour/i }).click();

    let steps = 0;
    for (;;) {
      const group = page.getByRole("group", { name: /tour step/i });
      await expect(group).toBeVisible();
      steps += 1;
      expect(steps, "the tour must be six steps or fewer").toBeLessThanOrEqual(6);
      const next = page.getByRole("button", { name: /^next$/i });
      if (await next.count()) {
        await next.click();
      } else {
        await page.getByRole("button", { name: /^done$/i }).click();
        break;
      }
    }
    expect(steps).toBeGreaterThan(1);
    await expect(page.getByRole("group", { name: /tour step/i })).not.toBeVisible();
  });

  test("can be skipped and does not come back", async ({ page }) => {
    await openReference(page);
    await page.getByRole("button", { name: /^skip$/i }).click();
    await expect(page.getByText(/first time here/i)).not.toBeVisible();

    await page.goto("/reference");
    await expect(page.getByText(/first time here/i)).not.toBeVisible();
  });

  test("can be re-opened after being dismissed", async ({ page }) => {
    await openReference(page);
    await page.getByRole("button", { name: /^skip$/i }).click();
    await page.goto("/reference");
    await page.getByRole("button", { name: /take the short tour/i }).click();
    await expect(page.getByRole("group", { name: /tour step/i })).toBeVisible();
  });
});

test.describe("copy link and print", () => {
  test.beforeEach(async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await mockApi(page);
  });

  test("copies a link that carries the depth", async ({ page }) => {
    await openReference(page, "/reference/tiers?depth=medium");
    await page.getByRole("button", { name: /copy link/i }).click();
    await expect(page.getByText(/copied/i)).toBeVisible();

    const copied = await page.evaluate(() => navigator.clipboard.readText());
    expect(copied).toContain("/reference/tiers");
    expect(copied).toContain("depth=medium");
  });

  test("copies a link to a specific section", async ({ page }) => {
    await openReference(page, "/reference/refusals?depth=medium");
    const heading = page.locator(".reference-prose h2").first();
    await heading.scrollIntoViewIfNeeded();
    await heading.hover();
    const copyButton = heading.locator(
      "button[aria-label='Copy a link to this section']",
    );
    await expect(copyButton).toBeVisible();
    await copyButton.click({ force: true });
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    expect(copied).toMatch(/#.+/);
    expect(copied).toContain("depth=medium");
  });

  test("keeps the safety notice in the print view", async ({ page }) => {
    await openReference(page, "/reference/limitations?depth=small");
    await page.emulateMedia({ media: "print" });
    // A printed page that has lost "not medical advice" is the artefact from
    // this project that could travel furthest with the least context.
    await expect(page.getByText(/not medical advice/i).first()).toBeVisible();
    // Navigation chrome is dropped.
    await expect(
      page.getByRole("navigation", { name: /^main$/i }),
    ).not.toBeVisible();
    await page.emulateMedia({ media: "screen" });
  });
});

test.describe("accessibility across the reference", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  for (const depth of ["small", "medium", "large"] as const) {
    test(`the ${depth} index passes an accessibility scan`, async ({ page }) => {
      await openReference(page, `/reference?depth=${depth}`);
      await expectNoAxeViolations(page);
    });
  }

  // One representative topic per depth, with real content on screen.
  for (const [topic, depth] of [
    ["what-this-is", "small"],
    ["refusals", "medium"],
    ["evaluation", "medium"],
    ["gates", "large"],
    ["configuration", "large"],
    ["api", "large"],
    ["glossary", "large"],
  ] as const) {
    test(`${topic} at ${depth} passes an accessibility scan`, async ({ page }) => {
      await openReference(page, `/reference/${topic}?depth=${depth}`);
      await expect(page.locator("article h1")).toBeVisible();
      await expectNoAxeViolations(page);
    });
  }

  test("the ? panel passes an accessibility scan", async ({ page }) => {
    await openReference(page, "/reference/refusals?depth=medium");
    await page.locator(".reference-prose h2 button[aria-label^='What does']").first().click();
    await expect(page.getByRole("dialog", { name: /explanation/i })).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("the search results pass an accessibility scan", async ({ page }) => {
    await openReference(page);
    await page.getByLabel(/search the reference/i).fill("gate");
    await expect(page.getByRole("listbox", { name: /search results/i })).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("renders in dark mode without contrast violations", async ({ browser }) => {
    const context = await browser.newContext({ colorScheme: "dark" });
    const page = await context.newPage();
    await mockApi(page);
    try {
      for (const path of [
        "/reference?depth=small",
        "/reference/refusals?depth=medium",
        "/reference/gates?depth=large",
      ]) {
        await openReference(page, path);
        await expectNoAxeViolations(page);
      }
    } finally {
      await context.close();
    }
  });

  test("is navigable by keyboard from the depth switcher into a topic", async ({
    page,
  }) => {
    await openReference(page);
    let reached = false;
    for (let index = 0; index < 40 && !reached; index += 1) {
      await page.keyboard.press("Tab");
      const focused = page.locator(":focus");
      const text = ((await focused.textContent()) ?? "").trim();
      if (/^(Small|Medium|Large)$/.test(text)) {
        await page.keyboard.press("Enter");
        reached = true;
      }
    }
    expect(reached, "the depth switcher was reachable by Tab").toBe(true);
    await expect(page).toHaveURL(/depth=/);
  });
});
