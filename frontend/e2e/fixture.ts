import { expect, test as base, type Page } from "@playwright/test";
import { pbkdf2Sync } from "node:crypto";

export const api = "http://127.0.0.1:8310/api/v1";
const headers = { Authorization: "Bearer synthetic-caregiver" };
const pin = { salt: "example", hash: pbkdf2Sync("1234", "example", 200000, 32, "sha256").toString("hex") };

export const test = base.extend<{ childId: string; diagnostics: void }>({
  diagnostics: [async ({ page }, provide, info) => {
    const events: string[] = [];
    const errors: string[] = [];
    const path = (url: string) => new URL(url).pathname;
    page.on("response", (r) => {
      if (!r.url().startsWith(api) && r.status() < 400) return;
      const trace = r.headers()["x-trace-id"] ?? r.request().headers().traceparent?.split("-")[1];
      const line = [r.status(), path(r.url()), trace].join(" ");
      events.push(line);
      if (r.status() >= 400) errors.push(line);
    });
    page.on("requestfailed", (r) => {
      const line = [path(r.url()), r.failure()?.errorText].join(" ");
      events.push(line);
      if (r.url().startsWith(api) && r.failure()?.errorText !== "net::ERR_ABORTED") errors.push(line);
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text().split("?")[0]);
    });
    page.on("pageerror", (err) => errors.push(err.message));
    await provide();
    await info.attach("network-and-console", { body: [...events, ...errors].join("\n"), contentType: "text/plain" });
    expect(errors).toEqual([]);
  }, { auto: true }],
  childId: async ({ page, request }, provide) => {
    const r = await request.post(api + "/children", { headers, data: { display_name: "Synthetic" } });
    expect(r.status()).toBe(201);
    const childId: string = (await r.json()).data.id;
    await page.addInitScript(({ childId, pin }) => {
      if (location.origin !== "http://127.0.0.1:3310" || localStorage.getItem("fahm.v1")) return;
      localStorage.setItem("fahm.v1", JSON.stringify({
        v: 1, pin, ownerId: "user_test_caregiver",
        child: { name: "Synthetic", gender: "boy", games: 2, grid: 24, motion: false, loves: [] },
        remote: { childId, boardId: null, tiles: {} },
      }));
    }, { childId, pin });
    await provide(childId);
  },
});

export async function unlock(page: Page) {
  for (const name of "1234") await page.getByRole("button", { name, exact: true }).click();
}

export async function read(page: Page, path: string) {
  const r = await page.request.get(api + path, { headers });
  expect(r.status()).toBe(200);
  return (await r.json()).data;
}
export { expect };
