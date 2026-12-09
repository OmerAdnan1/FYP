import { expect, type Page, test } from "@playwright/test";

/**
 * The version-control loop in the browser: edit → submit → comment → return → new draft →
 * edit → submit → "changes since last reviewed" → compare → approve.
 *
 * Next 16 keeps the page you left in the DOM, hidden: text and test-id locators are
 * filtered to what is visible (role locators already skip hidden elements).
 */

async function logInAs(page: Page, email: string) {
  await page.goto("/login");
  await page.getByRole("button", { name: new RegExp(email) }).click();
  const role = email.split("@")[0]; // author or reviewer
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText(`(${role}, Alpha)`);
}

async function replaceSource(page: Page, text: string) {
  const source = page.getByRole("textbox", {
    name: "Section source (Markdown)",
  });
  await source.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText(text);
  await page.getByRole("button", { name: "Save section" }).click();
  await expect(
    page.getByText("Saved", { exact: true }).filter({ visible: true }),
  ).toBeVisible();
}

async function expectState(page: Page, state: string) {
  await expect(
    page.getByTestId("version-status").filter({ visible: true }),
  ).toContainText(state);
}

test("a document goes from draft to approved, with review and compare", async ({
  page,
}) => {
  const title = `E2E ${Date.now()}`;

  // The author writes v1 and submits it.
  await logInAs(page, "author@alpha.example");
  await page.goto("/documents");
  await page.getByLabel("Title").fill(title);
  await page.getByRole("button", { name: "New document" }).click();
  await page.waitForURL(/\/documents\/versions\//);
  const v1 = page.url();
  await replaceSource(page, "## Introduction\n\nWe deliver in six weeks.\n");
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expectState(page, "submitted");

  // The reviewer comments on exact words, then returns v1.
  await logInAs(page, "reviewer@alpha.example");
  await page.goto(v1);
  await page
    .getByRole("textbox", { name: "Section source (Markdown)" })
    .click();
  await page.keyboard.press("ControlOrMeta+Home");
  await page.keyboard.press("Shift+End"); // selects "## Introduction"
  await page
    .getByLabel("Comment on the selected words")
    .fill("Name the client here.");
  await page.getByRole("button", { name: "Add comment" }).click();
  await expect(
    page.getByTestId("comments").filter({ visible: true }),
  ).toContainText("## Introduction");
  await page.getByRole("button", { name: "Return for changes" }).click();
  await expectState(page, "returned");

  // The author starts v2, sees the comment, changes the duration and submits.
  await logInAs(page, "author@alpha.example");
  await page.goto(v1);
  await page.getByRole("button", { name: "Start a new draft" }).click();
  await page.waitForURL((url) => url.href !== v1);
  const v2 = page.url();
  await expect(
    page.getByTestId("comments").filter({ visible: true }),
  ).toContainText("Name the client here.");
  await replaceSource(page, "## Introduction\n\nWe deliver in eight weeks.\n");
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expectState(page, "submitted");

  // The reviewer sees what changed since v1, then approves v2.
  await logInAs(page, "reviewer@alpha.example");
  await page.goto(v2);
  await page.getByRole("link", { name: "See what changed since then" }).click();
  await expect(
    page.getByTestId("compare-summary").filter({ visible: true }),
  ).toContainText("1 edited");
  await expect(
    page.getByTestId("value-changes").filter({ visible: true }),
  ).toContainText("six weeks");
  await expect(
    page.getByTestId("value-changes").filter({ visible: true }),
  ).toContainText("eight weeks");
  await page.goto(v2);
  await page.getByRole("button", { name: "Approve" }).click();
  await expectState(page, "approved");
});
