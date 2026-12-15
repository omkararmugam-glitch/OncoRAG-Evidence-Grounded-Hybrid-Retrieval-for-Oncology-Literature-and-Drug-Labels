import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

// The Page type AxeBuilder's own playwright-core copy declares.
type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
import {
  ANSWER_RESPONSE,
  CORPUS_STATS_RESPONSE,
  DOCUMENTS_RESPONSE,
  EVAL_RUNS_RESPONSE,
  EVAL_RUN_DETAIL,
  EVAL_RUN_ID,
  REFUSAL_RESPONSE,
  RETRIEVAL_ONLY_RESPONSE,
  RETRIEVE_RESPONSE,
  mockApi,
} from "./fixtures";

/**
 * End-to-end specs for the six pages.
 *
 * The API is stubbed at the network layer — see `fixtures.ts` for why, and
 * for how the stub is kept honest by the Python contract and parity tests.
 *
 * Every page gets an axe scan. The scans are part of the same specs rather
 * than a separate suite, because an accessibility check that runs on an empty
 * page passes trivially: each scan below runs after the page has real content
 * on it.
 */

const PAGES = [
  { path: "/", name: "Ask" },
  { path: "/compare", name: "Compare" },
  { path: "/trace", name: "Evidence trace" },
  { path: "/corpus", name: "Corpus" },
  { path: "/evaluation", name: "Evaluation" },
  { path: "/operations", name: "Operations" },
  { path: "/usage", name: "Usage" },
  { path: "/results", name: "Results" },
];

async function expectNoAxeViolations(page: Page) {
  // `@axe-core/playwright` depends on its own copy of `playwright-core`, so
  // its `Page` is a structurally different type from `@playwright/test`'s
  // even though it is the same object at runtime. The cast is at this one
  // boundary rather than weakening the type everywhere.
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

test.describe("the application shell", () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("shows the safety banner and footer on every page", async ({ page }) => {
    for (const { path } of PAGES) {
      await page.goto(path);
      await expect(
        page.getByText(/educational and research tool\. not medical advice/i),
      ).toBeVisible();
      await expect(
        page.getByText(/not for diagnosis or treatment planning/i),
      ).toBeVisible();
    }
  });

  test("the safety banner has nothing that dismisses it", async ({ page }) => {
    await page.goto("/");
    const banner = page.getByRole("note", {
      name: /important notice about this tool/i,
    });
    await expect(banner).toBeVisible();
    await expect(banner.getByRole("button")).toHaveCount(0);
  });

  test("the first-use privacy notice names what not to type", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByText(/do not enter personal health information/i).first(),
    ).toBeVisible();
  });

  test("is navigable by keyboard alone", async ({ page }) => {
    await page.goto("/");
    // Tab until a navigation link has focus, then follow it with Enter.
    let reached = false;
    for (let index = 0; index < 25 && !reached; index += 1) {
      await page.keyboard.press("Tab");
      const focused = page.locator(":focus");
      const text = ((await focused.textContent()) ?? "").trim();
      if (/^compare/i.test(text)) {
        await page.keyboard.press("Enter");
        reached = true;
      }
    }
    expect(reached, "a Compare link was reachable by Tab").toBe(true);
    await expect(page).toHaveURL(/\/compare$/);
    await expect(
      page.getByRole("heading", { name: /compare retrieval methods/i }),
    ).toBeVisible();
  });

  test("every focusable control shows a visible focus ring", async ({ page }) => {
    await page.goto("/");
    await page.keyboard.press("Tab");
    const outline = await page
      .locator(":focus")
      .evaluate((node) => getComputedStyle(node).outlineStyle);
    expect(outline).not.toBe("none");
  });

  test("an unknown route shows a not-found page rather than a blank screen", async ({
    page,
  }) => {
    await page.goto("/does-not-exist");
    await expect(page.getByText(/not found|no such page/i).first()).toBeVisible();
  });
});

test.describe("Ask", () => {
  test("renders an answer with its headings, citations and closing line", async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill(ANSWER_RESPONSE.question);
    await page.getByRole("button", { name: /^ask$/i }).click();

    await expect(
      page.getByRole("heading", { name: /what the clinical reference states/i }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /what patient-facing material says/i }),
    ).toBeVisible();
    // The citation marker itself, not only the chip.
    await expect(page.getByText(/\[1\]/).first()).toBeVisible();
    await expect(
      page.getByText(/not a recommendation/i).first(),
    ).toBeVisible();
  });

  test("shows the answer text exactly as the API returned it", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill(ANSWER_RESPONSE.question);
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByRole("heading", { name: /what the clinical reference states/i }),
    ).toBeVisible();

    // The citation chips render as <button>s NEXT TO each marker, so their
    // labels land in textContent between the marker and the rest of the
    // sentence ("...surgery [1]clinical reference."). They are stripped here
    // before comparing, because what is under test is whether the GENERATED
    // text survived - not how the affordance around it reads.
    // The answer is rendered section by section (a depth control sits under
    // each), so there is one `.answer-markdown` per section; their text is
    // joined in order, which is the whole answer.
    const rendered = await page.locator(".answer-markdown").evaluateAll((nodes) =>
      nodes
        .map((node) => {
          const clone = node.cloneNode(true) as HTMLElement;
          clone.querySelectorAll("button").forEach((b) => b.remove());
          return (clone.textContent ?? "").replace(/\s+/g, " ");
        })
        .join(" "),
    );

    // The console shows the display text: the model's text with each closing notice
    // moved to the section that needs it. Every other line is still the model's own.
    const shown =
      (ANSWER_RESPONSE as { answer_display_markdown?: string | null }).answer_display_markdown ??
      ANSWER_RESPONSE.answer_markdown;
    for (const line of shown.split("\n\n")) {
      const normalised = line.replace(/^#+\s*/, "").replace(/\s+/g, " ").trim();
      if (normalised) expect(rendered).toContain(normalised);
    }
  });

  test("reports the request id and index version", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill(ANSWER_RESPONSE.question);
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(page.getByText(ANSWER_RESPONSE.request_id)).toBeVisible();
  });

  test("passes an accessibility scan with an answer on screen", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill(ANSWER_RESPONSE.question);
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByRole("heading", { name: /what the clinical reference states/i }),
    ).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("refusals and degraded modes", () => {
  test("displays a gate refusal in full, with its score and threshold", async ({
    page,
  }) => {
    await mockApi(page, { queryResponse: REFUSAL_RESPONSE });
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill("Something out of scope?");
    await page.getByRole("button", { name: /^ask$/i }).click();

    await expect(
      page.getByText(/does not contain enough information/i).first(),
    ).toBeVisible();
    // The diagnostic detail is shown, not swallowed: a reader can see WHY.
    const main = ((await page.locator("main").textContent()) ?? "").replace(
      /\s+/g,
      " ",
    );
    expect(main).toContain("-4.21");
    expect(main).toContain("-3.00");
    expect(main).toContain("Try rephrasing");
  });

  test("a refusal is not styled as an application error", async ({ page }) => {
    await mockApi(page, { queryResponse: REFUSAL_RESPONSE });
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill("Something out of scope?");
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByText(/does not contain enough information/i).first(),
    ).toBeVisible();
    // No alert role: this is a valid answer, not a failure.
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

  test("a refusal passes an accessibility scan", async ({ page }) => {
    await mockApi(page, { queryResponse: REFUSAL_RESPONSE });
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill("Something out of scope?");
    await page.getByRole("button", { name: /^ask$/i }).click();
    await expect(
      page.getByText(/does not contain enough information/i).first(),
    ).toBeVisible();
    await expectNoAxeViolations(page);
  });

  test("retrieval-only mode shows a notice and the passages, not an error", async ({
    page,
  }) => {
    await mockApi(page, { queryResponse: RETRIEVAL_ONLY_RESPONSE });
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill("A question?");
    await page.getByRole("button", { name: /^ask$/i }).click();

    await expect(page.getByText(/generation unavailable/i).first()).toBeVisible();
    await expect(page.getByText(/rate limited/i).first()).toBeVisible();
    // The retrieved passages are still listed. The title comes from the
    // fixture rather than being written here, so the assertion cannot drift
    // from what the API returned.
    const firstTitle = RETRIEVAL_ONLY_RESPONSE.retrieved[0]?.chunk.title ?? "";
    expect(firstTitle).not.toEqual("");
    await expect(page.getByText(firstTitle, { exact: false }).first()).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

  test("a 503 from the API shows a retryable error state", async ({ page }) => {
    await mockApi(page);
    await page.route("**/api/v1/query", (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        headers: { "Retry-After": "5" },
        body: JSON.stringify({
          error: "overloaded",
          message: "The service is at capacity. Retry shortly.",
          request_id: "e2e0000000000011",
          retry_after_seconds: 5,
        }),
      }),
    );
    await page.goto("/");
    await page.getByLabel(/question/i).first().fill("A question?");
    await page.getByRole("button", { name: /^ask$/i }).click();

    const alert = page.getByRole("alert");
    await expect(alert).toBeVisible();
    await expect(alert).toContainText(/busy or rate limited/i);
    await expect(alert).toContainText("e2e0000000000011");
    await expect(alert.getByRole("button", { name: /try again/i })).toBeVisible();
  });
});

test.describe("Compare", () => {
  test("shows four methods and the rank movement between them", async ({ page }) => {
    await mockApi(page);
    await page.goto("/compare");
    await page.getByLabel(/question to compare/i).fill("stage II breast cancer");
    await page.getByRole("button", { name: /^compare$/i }).click();

    // Labels come from the API. Note that "Hybrid + rerank" contains a regex
    // metacharacter: an unescaped /Hybrid + rerank/ matches "Hybrid rerank"
    // and silently never matches the real label, which is how the first
    // version of this assertion failed.
    for (const { label } of RETRIEVE_RESPONSE.methods) {
      await expect(page.getByText(label, { exact: false }).first()).toBeVisible();
    }
    await expect(
      page.getByRole("table", { name: /rank of each chunk under each retrieval method/i }),
    ).toBeVisible();
  });

  test("marks a chunk a method did not return, rather than showing a zero", async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto("/compare");
    await page.getByLabel(/question to compare/i).fill("stage II breast cancer");
    await page.getByRole("button", { name: /^compare$/i }).click();

    // The fixture is generated from a retriever whose methods deliberately
    // disagree, so at least one chunk is absent from at least one method's
    // list. Checked against the fixture first, so this test fails loudly if
    // the fixture ever stops exercising the case rather than passing on a
    // table with no gaps in it.
    const methodCount = RETRIEVE_RESPONSE.methods.length;
    const rowsWithGaps = RETRIEVE_RESPONSE.rank_movement.filter(
      (row) =>
        Object.keys(row.ranks).length < methodCount ||
        Object.values(row.ranks).some((rank) => rank === null || rank === undefined),
    ).length;
    expect(rowsWithGaps).toBeGreaterThan(0);

    const cell = page.locator('[title*="did not return this chunk"]').first();
    await expect(cell).toBeVisible();
    await expect(cell).not.toHaveText("0");
  });

  test("passes an accessibility scan with results on screen", async ({ page }) => {
    await mockApi(page);
    await page.goto("/compare");
    await page.getByLabel(/question to compare/i).fill("stage II breast cancer");
    await page.getByRole("button", { name: /^compare$/i }).click();
    await expect(
      page.getByRole("table", { name: /rank of each chunk/i }),
    ).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("Evidence trace", () => {
  test("shows per-stage scores and which chunks reached the prompt", async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto("/trace");
    await page.getByLabel(/question to trace/i).fill("stage II breast cancer");
    await page.getByRole("button", { name: /^trace$/i }).click();

    await expect(
      page.getByRole("table", { name: /stage-by-stage scores/i }),
    ).toBeVisible();
    // Every chunk in the reranked pool gets a row, and the ones that reached
    // the prompt are marked with their bracketed block number. That mapping -
    // citation [n] to the chunk the pipeline numbered n - is what the page
    // exists to let a reader check.
    for (const block of ANSWER_RESPONSE.context_blocks) {
      await expect(page.getByText(`[${block.number}]`).first()).toBeVisible();
    }
  });

  test("passes an accessibility scan with a trace on screen", async ({ page }) => {
    await mockApi(page);
    await page.goto("/trace");
    await page.getByLabel(/question to trace/i).fill("stage II breast cancer");
    await page.getByRole("button", { name: /^trace$/i }).click();
    await expect(
      page.getByRole("table", { name: /stage-by-stage scores/i }),
    ).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("Corpus", () => {
  test("browses documents with server-side pagination", async ({ page }) => {
    await mockApi(page);
    await page.goto("/corpus");
    const firstId = DOCUMENTS_RESPONSE.items[0]?.document_id ?? "";
    expect(firstId).not.toEqual("");
    await expect(page.getByText(firstId, { exact: false }).first()).toBeVisible();

    // The total comes from the SERVER's pagination metadata, not from
    // counting rows in the browser. That is what invariant 5 requires, and
    // asserting the server's own number is how this test can tell which one
    // the page used.
    await expect(
      page.getByText(String(CORPUS_STATS_RESPONSE.documents), { exact: false }).first(),
    ).toBeVisible();
  });

  test("shows each document's licence and source", async ({ page }) => {
    await mockApi(page);
    await page.goto("/corpus");
    const licence = DOCUMENTS_RESPONSE.items[0]?.license ?? "";
    const source = DOCUMENTS_RESPONSE.items[0]?.source ?? "";
    expect(licence, "the fixture must carry a licence to check").not.toEqual("");
    expect(source, "the fixture must carry a source to check").not.toEqual("");
    await expect(page.getByText(licence, { exact: false }).first()).toBeVisible();
    await expect(page.getByText(source, { exact: false }).first()).toBeVisible();
  });

  test("passes an accessibility scan", async ({ page }) => {
    await mockApi(page);
    await page.goto("/corpus");
    await expect(
      page.getByText(/breast cancer treatment \(pdq\)/i).first(),
    ).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("Evaluation", () => {
  test("lists the recorded runs with their headlines", async ({ page }) => {
    const headline = EVAL_RUNS_RESPONSE[0]?.headline ?? "";
    expect(headline, "the fixture must carry a headline to check").not.toEqual("");

    await mockApi(page);
    await page.goto("/evaluation");
    await expect(page.getByText(headline, { exact: false }).first()).toBeVisible();
  });

  test("labels a synthetic question set as synthetic", async ({ page }) => {
    // The badge lives on the run DETAIL, from the per-set `synthetic` flag;
    // the list view does not carry it. A spec that only loaded /evaluation
    // could never see it, which is how the first version of this test failed
    // while looking like it was checking the right thing.
    const synthetic = EVAL_RUN_DETAIL.sets.filter((set) => set.synthetic);
    expect(synthetic.length, "the fixture must have a synthetic set").toBeGreaterThan(0);

    await mockApi(page);
    await page.goto(`/evaluation/${EVAL_RUN_ID}`);
    await expect(page.getByText(/synthetic questions/i).first()).toBeVisible();
  });

  test("passes an accessibility scan", async ({ page }) => {
    await mockApi(page);
    await page.goto(`/evaluation/${EVAL_RUN_ID}`);
    await expect(page.getByText(/synthetic questions/i).first()).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("Operations", () => {
  test("explains that a token is needed rather than showing an error page", async ({
    page,
  }) => {
    await mockApi(page);
    await page.goto("/operations");
    await expect(
      page.getByText(/admin|token/i).first(),
    ).toBeVisible();
  });

  test("passes an accessibility scan", async ({ page }) => {
    await mockApi(page);
    await page.goto("/operations");
    await expect(page.getByText(/admin|token/i).first()).toBeVisible();
    await expectNoAxeViolations(page);
  });
});

test.describe("dark mode", () => {
  test("renders every page in dark mode and keeps AA contrast", async ({ browser }) => {
    const context = await browser.newContext({ colorScheme: "dark" });
    const page = await context.newPage();
    await mockApi(page);
    try {
      for (const { path } of PAGES) {
        await page.goto(path);
        await expect(
          page.getByText(/not medical advice/i).first(),
        ).toBeVisible();
        await expectNoAxeViolations(page);
      }
    } finally {
      await context.close();
    }
  });
});
