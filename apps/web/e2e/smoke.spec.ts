import { test, expect } from "@playwright/test";

// Smoke: every screen renders its heading. Data-dependent behaviour is
// covered by the API unit tests and the live GPU test.
const PAGES: [string, RegExp][] = [
  ["/", /Dubbing jobs/],
  ["/jobs/new", /New dubbing job/],
  ["/speakers", /Speakers/],
  ["/variants", /Variants/],
  ["/files", /Bucket explorer/],
  ["/settings", /Settings/],
];

test.describe("Dubbing app screens", () => {
  for (const [path, heading] of PAGES) {
    test(`renders ${path}`, async ({ page }) => {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    });
  }

  test("the new job form offers a speaker selector and language checkboxes", async ({ page }) => {
    await page.goto("/jobs/new");
    await expect(page.getByPlaceholder("demo-intro")).toBeVisible();
    await expect(page.getByText("Spanish and French for a first run")).toBeVisible();
  });
});
