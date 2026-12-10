import { expect, test } from "@playwright/test";

/**
 * The projects list (plan #42, task 4): a real document shows up as a project at the
 * Draft stage, the author gets a "pick up where you left off" card, and the filters work.
 * Works with demo data on or off.
 */
test("a new document appears in the projects list", async ({ page }) => {
  const title = `E2E projects ${Date.now()}`;

  await page.goto("/login");
  await page.getByRole("button", { name: /author@alpha\.example/ }).click();
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText("(author, Alpha)");

  // "New project" still goes to the documents form until the Brief has a backend.
  await page.goto("/projects");
  await page.getByRole("link", { name: "New project" }).click();
  await page.waitForURL(/\/documents$/);
  await page.getByLabel("Title").fill(title);
  await page.getByRole("button", { name: "New document" }).click();
  await page.waitForURL(/\/documents\/versions\//);

  await page.goto("/projects");
  const row = page.getByTestId("project-row").filter({ hasText: title });
  await expect(row).toBeVisible();
  await expect(row).toContainText("Draft · v1");
  await expect(row).toContainText("Tender response");
  await expect(page.getByTestId("resume-card")).toBeVisible();

  // "Mine" keeps my new project; "Exported" doesn't list it.
  await page.getByRole("button", { name: /^Mine/ }).click();
  await expect(row).toBeVisible();
  await page.getByRole("button", { name: /^Exported/ }).click();
  await expect(row).toBeHidden();
});
