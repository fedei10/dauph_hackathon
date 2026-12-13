import { clerk, clerkSetup, setupClerkTestingToken } from "@clerk/testing/playwright";
import { expect, test } from "@playwright/test";

test("synthetic caregiver signs in and out on the Clerk development instance", async ({ page }) => {
  const secretKey = process.env.FAHM_CLERK_TEST_SECRET_KEY!;
  const publishableKey = process.env.FAHM_CLERK_TEST_PUBLISHABLE_KEY!;
  process.env.CLERK_SECRET_KEY = secretKey;
  process.env.CLERK_PUBLISHABLE_KEY = publishableKey;
  await clerkSetup({ secretKey, publishableKey, dotenv: false });
  await setupClerkTestingToken({ page });
  await page.goto("/");
  await clerk.signIn({ page, emailAddress: "fahm+clerk_test@example.com" });
  await expect.poll(() => page.evaluate(() => !!window.Clerk.session)).toBe(true);
  await clerk.signOut({ page });
  await expect.poll(() => page.evaluate(() => !!window.Clerk.session)).toBe(false);
});
