import { expect, test } from "@playwright/test";

test.describe("CargoShare 390x844 Mobile E2E Flows", () => {
  test("login shell, role selector cards, and EN/HI/MR language toggle fit 390px viewport", async ({
    page,
  }) => {
    await page.goto("/login");

    await expect(page.getByRole("heading", { name: /CargoShare/i })).toBeVisible();
    await expect(page.getByText("Trader / Exporter")).toBeVisible();
    await expect(page.getByText("Logistics Provider")).toBeVisible();
    await expect(page.getByText("Driver / Loader")).toBeVisible();

    // Verify no horizontal overflow on 390x844 phone screen
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow).toBe(false);

    // Switch locale EN -> HI -> MR -> EN
    await page.getByRole("button", { name: "हिं" }).click();
    await expect(page.getByRole("heading", { name: "कार्गोशेयर" })).toBeVisible();

    await page.getByRole("button", { name: "म" }).click();
    await expect(page.getByRole("heading", { name: "कार्गोशेअर" })).toBeVisible();

    await page.getByRole("button", { name: "EN" }).click();
    await expect(page.getByRole("heading", { name: "CargoShare" })).toBeVisible();
  });

  test("unauthenticated protected role routes redirect cleanly to /login", async ({
    page,
  }) => {
    for (const path of ["/trader", "/provider", "/driver", "/admin"]) {
      await page.goto(path);
      await expect(page).toHaveURL(/\/login$/);
    }
  });
});
