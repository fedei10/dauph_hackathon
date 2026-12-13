import { test, expect } from "./fixture";

test("upgrade removes old Fahm assets and preserves other origin caches", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(async () => {
    await caches.open("fahm-1");
    await caches.open("other-app");
    await navigator.serviceWorker.register("/previous-sw.js");
    await navigator.serviceWorker.ready;
    await navigator.serviceWorker.register("/sw.js");
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller?.scriptURL.endsWith("/sw.js")) {
      await new Promise(resolve => navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true }));
    }
  });
  const names = await page.evaluate(() => caches.keys());
  expect(names).not.toContain("fahm-1");
  expect(names).toContain("other-app");
});

test("offline reload opens a cached child routine without API access", async ({ page, context, childId }) => {
  await page.goto("/child/day");
  await expect(page.getByRole("tab", { name: "الصباح" })).toBeVisible();
  await page.evaluate(async () => { await navigator.serviceWorker.ready; });
  await expect.poll(() => page.evaluate(async () => !!(await caches.match("/child/day")))).toBe(true);
  await expect.poll(() => page.evaluate(async () => !!(await caches.match("/audio/fahm/music/daily_routine.mp3")))).toBe(true);
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem("fahm.v1")!).remote.childId)).toBe(childId);
  await page.evaluate(async () => {
    for (const file of ["/assets/pictograms/colour/wake-boy.svg", "/audio/fahm/sfx/activity_start.mp3"]) {
      if (!(await caches.match(file))) throw new Error("Missing offline file " + file);
    }
  });
  await context.setOffline(true);
  const response = await page.reload();
  expect(response?.fromServiceWorker()).toBe(true);
  await page.getByRole("tab", { name: "الصباح" }).click();
  await expect(page.getByText("نفيق", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "كمّلت" }).click();
  await expect(page.getByRole("status", { name: "2 / 5" })).toBeVisible();
});
