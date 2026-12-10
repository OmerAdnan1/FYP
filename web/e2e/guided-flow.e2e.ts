import { expect, test } from "@playwright/test";

/**
 * The guided flow on demo data (plan #42, task 11): Brief → Template → Requirements →
 * Evidence → Checklist → the project's overview. Nothing here is saved; the steps run
 * on the demo Beta tender. Needs NEXT_PUBLIC_DEMO_DATA=true (playwright.config.ts sets
 * it for the web server it starts).
 *
 * Next 16 keeps the page you left in the DOM, hidden: text and test-id locators are
 * filtered to what is visible (role locators already skip hidden elements).
 */
test("an author walks the guided steps on demo data", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /author@alpha\.example/ }).click();
  await expect(
    page.getByTestId("current-user").filter({ visible: true }),
  ).toContainText("(author, Alpha)");

  // Brief.
  await page.goto("/projects/new");
  await expect(
    page.getByRole("heading", { name: "What are we writing?" }),
  ).toBeVisible();
  const demoOn = await page
    .getByTestId("demo-notice")
    .filter({ visible: true })
    .isVisible();
  test.skip(
    !demoOn,
    "Demo data is off: a reused dev server was started without NEXT_PUBLIC_DEMO_DATA=true.",
  );
  await page.getByRole("button", { name: "Continue to template" }).click();
  await page.waitForURL(/\/projects\/demo-beta-tender\/template$/);

  // Template.
  await expect(
    page.getByRole("heading", { name: "Choose the template" }),
  ).toBeVisible();
  await expect(
    page.getByRole("radio", { name: /Tender response/ }),
  ).toBeChecked();
  await page
    .getByRole("link", { name: "Read the RFP and list requirements" })
    .click();
  await page.waitForURL(/\/requirements$/);

  // Requirements: keep the unclear one, and look up a split one in the RFP.
  await expect(
    page.getByRole("heading", { name: "Check what Beta is asking for" }),
  ).toBeVisible();
  await expect(
    page
      .getByText("1 unclear requirement still to check")
      .filter({ visible: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Keep as is" }).click();
  await expect(
    page
      .getByText("1 unclear requirement left as is")
      .filter({ visible: true }),
  ).toBeVisible();
  await page
    .getByRole("button", {
      name: "Keep spare laptops and network parts on site.",
    })
    .click();
  await expect(
    page.getByText("Page 6 · clause 3.2").filter({ visible: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Find our evidence" }).click();
  await page.waitForURL(/\/evidence$/);

  // Evidence.
  await expect(
    page.getByRole("heading", { name: "What your knowledge says" }),
  ).toBeVisible();
  await expect(
    page.getByTestId("evidence-summary").filter({ visible: true }),
  ).toContainText("Conflict");
  await page.getByRole("button", { name: "Show all 15 requirements" }).click();
  await expect(
    page.getByTestId("evidence-row").filter({ visible: true }),
  ).toHaveCount(15);
  await page.getByRole("link", { name: "Continue to checklist" }).click();
  await page.waitForURL(/\/checklist$/);

  // Checklist: a person picks the uptime figure and gives a fee with its source.
  await expect(
    page.getByRole("heading", { name: "Before Quorum writes" }),
  ).toBeVisible();
  await page
    .getByRole("radio", { name: "99.5% (Alpha support SLA, page 2)" })
    .check();
  await page.getByLabel("Monthly fee per user").fill("USD 30");
  await page.getByRole("button", { name: "Build the draft" }).click();
  await expect(
    page
      .getByText("Say where these values came from", { exact: false })
      .filter({ visible: true }),
  ).toBeVisible();
  await page
    .getByLabel("Where these values came from")
    .fill("Agreed with finance, 8 Dec");
  await page.getByRole("button", { name: "Build the draft" }).click();

  await page.waitForURL(/\/projects\/demo-beta-tender$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Tender response for Beta",
  );
});
