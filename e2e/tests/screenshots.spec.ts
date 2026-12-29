import { devices, expect, test } from "@playwright/test";

import { PASSWORD } from "./helpers";

// Regenerates docs/screenshots on fresh demo data:
//   SCREENSHOTS=1 npx playwright test --grep @screenshots --project=desktop
const OUT = "../docs/screenshots";

test("@screenshots README images", async ({ browser, baseURL }, info) => {
  test.skip(info.project.name !== "desktop", "taken once, from the desktop project");
  const desktop = await browser.newContext({
    baseURL,
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 2,
  });
  const page = await desktop.newPage();
  await page.goto("/login");
  await page.getByLabel("Email").fill("daniel@brightline.example");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Today, / })).toBeVisible();
  await page.screenshot({ path: `${OUT}/dashboard.png` });

  await page.goto("/pipeline");
  await expect(page.getByRole("region", { name: "Negotiation" })).toBeVisible();
  await page.screenshot({ path: `${OUT}/pipeline.png` });

  await page.goto("/deals");
  await page.getByRole("link", { name: "Clinic wayfinding signage (3 branches)" }).click();
  await expect(page.getByRole("region", { name: "What happens next" })).toBeVisible();
  await page.getByRole("button", { name: "Done…" }).click();
  await page.getByRole("dialog").getByLabel("Next step").fill("Send install schedule for sign-off");
  await page.screenshot({ path: `${OUT}/next-step.png` });
  await page.keyboard.press("Escape");
  await page.screenshot({ path: `${OUT}/deal.png`, fullPage: true });

  await page.goto("/reports");
  await expect(page.getByText("Forecast, next six months")).toBeVisible();
  await page.screenshot({ path: `${OUT}/reports.png`, fullPage: true });

  await page.goto("/contacts/duplicates");
  await expect(page.getByText("Same phone").first()).toBeVisible();
  await page.screenshot({ path: `${OUT}/duplicates.png` });

  const visitor = await browser.newContext({
    baseURL,
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 2,
  });
  const form = await visitor.newPage();
  await form.goto("/f/brightline");
  await expect(form.getByRole("heading", { name: "Brightline Signs & Print" })).toBeVisible();
  await form.screenshot({ path: `${OUT}/web-form.png` });
  await visitor.close();
  await desktop.close();

  const phone = await browser.newContext({ baseURL, ...devices["Pixel 7"] });
  const mobile = await phone.newPage();
  await mobile.goto("/login");
  await mobile.getByLabel("Email").fill("mei@brightline.example");
  await mobile.getByLabel("Password").fill(PASSWORD);
  await mobile.getByRole("button", { name: "Sign in" }).click();
  await expect(mobile.getByRole("heading", { level: 1, name: /^Today, / })).toBeVisible();
  await mobile.screenshot({ path: `${OUT}/mobile-dashboard.png` });
  await mobile.goto("/deals");
  await mobile.getByRole("link", { name: "Bakery rebrand: signage and packaging" }).click();
  await expect(mobile.getByRole("region", { name: "What happens next" })).toBeVisible();
  await mobile.screenshot({ path: `${OUT}/mobile-deal.png` });
  await phone.close();
});
