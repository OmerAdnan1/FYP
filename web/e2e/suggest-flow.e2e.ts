import { expect, type Locator, type Page, test } from "@playwright/test";

/**
 * Suggestions (M10) in the browser, on fakes: the author asks for a change to selected
 * text and accepts it; then asks the whole document, accepts two proposals and rejects
 * one. Each Accept is one "suggestion accepted" commit; Reject writes nothing. Needs the
 * worker (started by playwright.config.ts).
 */

// The fake model's answer when the fake Memory has evidence (quorum_engine.drafting.fake).
const FAKE_SENTENCE = "We meet this need as set out in our company evidence.";

function source(page: Page): Locator {
  return page.getByRole("textbox", { name: "Section source (Markdown)" });
}

async function replaceSource(page: Page, text: string) {
  await source(page).click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText(text);
  await page.getByRole("button", { name: "Save section" }).click();
  await expect(
    page.getByText("Saved", { exact: true }).filter({ visible: true }),
  ).toBeVisible();
}

async function addSection(page: Page, title: string, body: string) {
  await page.getByLabel("New section title").fill(title);
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await page
    .getByTestId("section-list")
    .filter({ visible: true })
    .getByRole("button", { name: new RegExp(`\\d+\\. ${title}$`) })
    .click();
  await replaceSource(page, `## ${title}\n\n${body}\n`);
}

function proposal(page: Page, title: string): Locator {
  return page
    .getByTestId("suggestions")
    .filter({ visible: true })
    .getByRole("listitem")
    .filter({ hasText: `${title} · ` }); // the title line, not "supported"
}

async function ask(page: Page, instruction: string) {
  await page.getByLabel("What should change?").fill(instruction);
  await page.getByRole("button", { name: "Suggest a change" }).click();
  await expect(
    page.getByText("Review each proposal", { exact: false }),
  ).toBeVisible({ timeout: 120_000 });
}

test("an author asks for changes and decides on each one", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /author@alpha\.example/ }).click();
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText("(author, Alpha)");

  await page.goto("/documents");
  await page.getByLabel("Title").fill(`E2E suggest ${Date.now()}`);
  await page.getByRole("button", { name: "New document" }).click();
  await page.waitForURL(/\/documents\/versions\//);
  await replaceSource(
    page,
    "## Introduction\n\nWe send each laptop early.\nStaff meet a buddy.\n",
  );

  // Selected text: the third line only.
  await source(page).click();
  await page.keyboard.press("ControlOrMeta+Home");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Shift+End");
  await ask(page, "Make this more formal.");
  const first = proposal(page, "Introduction");
  await expect(first).toContainText("selected text");
  await expect(first.getByTestId("proposed-text")).toHaveText(FAKE_SENTENCE);
  await expect(first).toContainText("Claims: 1 supported");
  await first.getByRole("button", { name: "Accept" }).click();
  await expect(source(page)).toContainText(FAKE_SENTENCE);
  await expect(source(page)).toContainText("Staff meet a buddy.");

  // Whole document: three sections, all ticked by default.
  await addSection(page, "Onboarding", "New staff get a laptop on day one.");
  await addSection(page, "Support", "Our service desk answers by phone.");
  await page.getByRole("radio", { name: "Whole document" }).click();
  await expect(page.getByText("3 sections will be rewritten")).toBeVisible();
  await ask(page, "Use a warmer tone.");
  for (const title of ["Introduction", "Onboarding", "Support"]) {
    await expect(proposal(page, title)).toBeVisible();
  }
  await proposal(page, "Onboarding")
    .getByRole("button", { name: "Accept" })
    .click();
  await expect(
    page.getByText("Accepted the change to Onboarding"),
  ).toBeVisible();
  await proposal(page, "Support")
    .getByRole("button", { name: "Accept" })
    .click();
  await expect(page.getByText("Accepted the change to Support")).toBeVisible();
  await proposal(page, "Introduction")
    .getByRole("button", { name: "Reject" })
    .click();
  await expect(
    page.getByText("Rejected the change to Introduction"),
  ).toBeVisible();
  await expect(page.getByTestId("suggestions")).toHaveCount(0);

  const history = page.getByTestId("history").filter({ visible: true });
  await expect(
    history.getByText("suggestion accepted", { exact: false }),
  ).toHaveCount(3);
});
