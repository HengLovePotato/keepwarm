import { expect, test } from "@playwright/test";

import { signIn, watchConsole } from "./helpers";

test("the app works on a phone without sideways scrolling", async ({ page }) => {
  const errors = watchConsole(page);
  await signIn(page, "mei@brightline.example");
  const sideways = () =>
    page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
  expect(await sideways()).toBeLessThanOrEqual(1);
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Tasks" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tasks" })).toBeVisible();

  await page.goto("/deals");
  await page.getByRole("link", { name: "Bakery rebrand: signage and packaging" }).click();
  await expect(page.getByRole("region", { name: "What happens next" })).toContainText(
    "Book a tasting-room walkthrough",
  );
  expect(await sideways()).toBeLessThanOrEqual(1);
  expect(errors).toEqual([]);
});
