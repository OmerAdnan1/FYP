import { expect, test } from "@playwright/test";

/**
 * Generate (M7) in the browser, on fakes: the author creates a tender, generates the first
 * draft, and sees the requirement sections, a Gap where the fakes have no evidence, and
 * the coverage summary. Needs the worker (started by playwright.config.ts).
 */
test("an author generates a first draft and sees its coverage", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /author@alpha\.example/ }).click();
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText("(author, Alpha)");

  await page.goto("/documents");
  await page.getByLabel("Title").fill(`E2E generate ${Date.now()}`);
  await page.getByRole("button", { name: "New document" }).click();
  await page.waitForURL(/\/documents\/versions\//);

  await page.getByRole("button", { name: "Generate first draft" }).click();
  await expect(
    page.getByText("The first draft is ready", { exact: false }),
  ).toBeVisible({ timeout: 120_000 });

  const sections = page.getByTestId("section-list").filter({ visible: true });
  for (const title of ["Cover letter", "Service desk", "Commercials"]) {
    await expect(sections).toContainText(title);
  }
  const coverage = page
    .getByTestId("coverage-summary")
    .filter({ visible: true });
  await expect(coverage).toContainText("Supported:");
  await expect(coverage).toContainText("Gap:");
  await expect(coverage).toContainText("Not applicable: 1");
  // Generate is offered only on an empty draft.
  await expect(
    page.getByRole("button", { name: "Generate first draft" }),
  ).toHaveCount(0);
});
