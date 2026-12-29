import { expect, test } from "@playwright/test";

import { nav, signIn, watchConsole } from "./helpers";

test.describe.configure({ mode: "serial" });

test("a rep works the day: next step, activity, win, pipeline move", async ({ page }) => {
  const errors = watchConsole(page);
  await signIn(page, "daniel@brightline.example");

  // The dashboard leads with what is overdue and what needs attention.
  await expect(page.getByText("Overdue (1)")).toBeVisible();
  const attention = page.getByRole("region", { name: "Needs attention" });
  await expect(attention.getByText("Showroom fleet graphics")).toBeVisible();

  // Open the deal with the overdue next step and complete it, scheduling the next one.
  await page.getByRole("link", { name: "Clinic wayfinding signage (3 branches)" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Clinic wayfinding signage (3 branches)",
  );
  await expect(page.getByText("Next step overdue")).toBeVisible();
  await page.getByRole("button", { name: "Done…" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Next step").fill("Send install schedule for sign-off");
  await dialog.getByRole("button", { name: "Done & schedule" }).click();
  await expect(dialog).toBeHidden();
  const plan = page.getByRole("region", { name: "What happens next" });
  await expect(plan.getByText("Send install schedule for sign-off")).toBeVisible();
  await expect(page.getByText("Next step overdue")).toBeHidden();
  await expect(page.getByText("Done: Call Dr. Priya about the install schedule")).toBeVisible();

  // Log a call: the deal is no longer going cold.
  await page.getByRole("radio", { name: /Call/ }).click();
  await page.getByLabel("What happened?").fill("Priya approved the Bangsar branch first.");
  await page.getByRole("button", { name: "Log call" }).click();
  await expect(page.getByText("Priya approved the Bangsar branch first.")).toBeVisible();
  await expect(page.getByText(/Going cold/)).toBeHidden();

  // Win it.
  await page.getByRole("button", { name: "Won", exact: true }).click();
  await expect(page.getByText("Marked as won")).toBeVisible();
  await expect(page.getByRole("button", { name: "Reopen" })).toBeVisible();

  // Move a deal on the board with its stage menu.
  await nav(page, "Pipeline");
  const proposal = page.getByRole("region", { name: "Proposal" });
  await page
    .getByLabel("Move Warehouse safety signage to stage")
    .selectOption({ label: "Proposal" });
  await expect(proposal.getByRole("link", { name: "Warehouse safety signage" })).toBeVisible();

  expect(errors).toEqual([]);
});

test("a deal without a plan gets one; a lost deal can be reopened", async ({ page }) => {
  const errors = watchConsole(page);
  await signIn(page, "raj@brightline.example");
  await nav(page, "Deals");
  await page.getByRole("link", { name: "Juice bar menu boards" }).click();
  await expect(page.getByText("This deal has no next step")).toBeVisible();
  await page.getByLabel("Next step").fill("Call Hafiz with two menu-board options");
  await page.getByRole("button", { name: "Set next step" }).click();
  await expect(page.getByText("This deal has no next step")).toBeHidden();

  await page.getByRole("button", { name: "Lost", exact: true }).click();
  await page.getByRole("dialog").getByLabel("Why was it lost?").selectOption("timing");
  await page.getByRole("dialog").getByRole("button", { name: "Mark as lost" }).click();
  await expect(page.getByText("Marked as lost (timing)")).toBeVisible();

  await page.getByRole("button", { name: "Reopen" }).click();
  await page.getByRole("dialog").getByLabel("Next step").fill("Check back after Chinese New Year");
  await page.getByRole("dialog").getByRole("button", { name: "Reopen" }).click();
  await expect(page.getByRole("region", { name: "What happens next" })).toContainText(
    "Check back after Chinese New Year",
  );
  expect(errors).toEqual([]);
});

test("an admin merges duplicate contacts and invites a teammate", async ({ page }) => {
  const errors = watchConsole(page);
  await signIn(page, "aisha@brightline.example");
  await nav(page, "Contacts");
  await page.getByRole("link", { name: /Possible duplicates \(2\)/ }).click();
  await page.getByRole("button", { name: "Keep Marcus Lee (left)" }).click();
  await expect(page.getByRole("button", { name: "Keep Marcus Lee (left)" })).toBeHidden();
  await expect(page.getByRole("button", { name: "Keep Farid Ismail (left)" })).toBeVisible();

  await nav(page, "Settings");
  await page.getByLabel("Teammate's email").fill("nurul@brightline.example");
  await page.getByRole("button", { name: "Create link" }).click();
  await expect(page.getByText("Send this link to nurul@brightline.example:")).toBeVisible();
  const link = await page.locator("code").filter({ hasText: "/join/" }).innerText();
  expect(link).toMatch(/\/join\/[\w-]{20,}$/);
  expect(errors).toEqual([]);
});

test("a web enquiry lands with the next rep in rotation", async ({ page, browser }) => {
  const errors = watchConsole(page);
  await page.goto("/f/brightline");
  await expect(page.getByRole("heading", { name: "Brightline Signs & Print" })).toBeVisible();
  await page.getByLabel("Your name").fill("Lisa Tan");
  await page.getByLabel("Email").fill("lisa@springfieldprint.example");
  await page.getByLabel("Company (optional)").fill("Springfield Florist");
  await page.getByLabel("How can we help?").fill("We need a new shop sign before February.");
  await page.getByRole("button", { name: "Send enquiry" }).click();
  await expect(page.getByText("Thanks, we've got your message.")).toBeVisible();

  // Raj had the last lead, so Daniel is next in rotation.
  const rep = await browser.newPage();
  const repErrors = watchConsole(rep);
  await signIn(rep, "daniel@brightline.example");
  await expect(rep.getByText("Reply to Lisa's web enquiry")).toBeVisible();
  await nav(rep, "Pipeline");
  await expect(
    rep
      .getByRole("region", { name: "Lead" })
      .getByRole("link", { name: "Springfield Florist: web enquiry" }),
  ).toBeVisible();
  await rep.close();
  expect([...errors, ...repErrors]).toEqual([]);
});
