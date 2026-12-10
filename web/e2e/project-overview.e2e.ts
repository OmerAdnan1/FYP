import { expect, test } from "@playwright/test";

/**
 * A project's overview (plan #42, task 5): open a real document from the projects list,
 * see its next step and versions, and go on to the draft editor.
 *
 * Next 16 keeps the page you left in the DOM, hidden: test-id locators are filtered to
 * what is visible (role locators already skip hidden elements).
 */
test("a project's overview leads to its draft", async ({ page }) => {
  const title = `E2E overview ${Date.now()}`;

  await page.goto("/login");
  await page.getByRole("button", { name: /author@alpha\.example/ }).click();
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText("(author, Alpha)");

  await page.goto("/documents");
  await page.getByLabel("Title").fill(title);
  await page.getByRole("button", { name: "New document" }).click();
  await page.waitForURL(/\/documents\/versions\//);
  const editorUrl = page.url();

  await page.goto("/projects");
  await page.getByRole("link", { name: title }).click();
  await page.waitForURL(/\/projects\/[^/]+$/);

  await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  await expect(
    page.getByRole("navigation", { name: "Progress" }),
  ).toContainText("Draft");
  await expect(
    page.getByTestId("next-step").filter({ visible: true }),
  ).toContainText("Send draft v1 for review");
  await expect(
    page.getByTestId("versions").filter({ visible: true }),
  ).toContainText("v1 · Draft");

  await page.getByRole("link", { name: "Open the draft" }).click();
  await page.waitForURL(editorUrl);
});
