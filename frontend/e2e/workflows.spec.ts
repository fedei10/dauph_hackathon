import { expect, test, unlock, read } from "./fixture";
import type { Page } from "@playwright/test";

async function draft(page: Page) {
  await page.goto("/parent/goals");
  await unlock(page);
  await page.getByRole("textbox").fill("Help Adam ask his teacher for assistance when he doesn't understand an exercise.");
  const created = page.waitForResponse(r => r.url().endsWith("/agents/plan"));
  await page.getByRole("button", { name: "حضّر الخطّة" }).click();
  const response = await created;
  expect(response.status()).toBe(202);
  const trace = response.request().headers().traceparent;
  expect(trace).toMatch(/^00-[0-9a-f]{32}-[0-9a-f]{16}-01$/);
  if (process.env.FAHM_QA_TRACE === "1") expect(response.headers()["x-trace-id"]).toBe(trace.split("-")[1]);
  const run = "/agents/runs/" + (await response.json()).data.run_id;
  await expect(page.getByText("الحكاية: القسم", { exact: true })).toBeVisible();
  expect((await read(page, run)).status).toBe("awaiting_approval");
  return run;
}

test("approval publishes exactly one story and exercise which the child can open", async ({ page, childId }) => {
  const run = await draft(page);
  const base = "/children/" + childId;
  expect((await read(page, base + "/stories")).items).toEqual([]);
  expect((await read(page, base + "/exercises")).items).toEqual([]);
  await page.getByRole("button", { name: "موافق، حطّها" }).click();
  await expect(page.getByText(/حاضرة. تلقاو الحكاية/)).toBeVisible();
  expect((await read(page, run)).status).toBe("completed");
  for (const kind of ["stories", "exercises"]) {
    expect((await read(page, base + "/" + kind)).items).toHaveLength(1);
  }
  await page.goto("/child");
  await page.getByRole("link", { name: "حكاياتي" }).click();
  await page.getByRole("button", { name: "القسم", exact: true }).click();
  await expect(page.getByText("أنا في القسم")).toBeVisible();
  await page.goto("/child/play");
  await expect(page.getByRole("button", { name: "وين عاوني؟" })).toBeVisible();
  const saved = page.waitForResponse(r => r.url().endsWith(base + "/exercise-sessions"));
  await page.getByRole("button", { name: "عاوني", exact: true }).click();
  const pick = await saved;
  expect(pick.status()).toBe(200);
  expect(pick.request().postDataJSON()).toMatchObject({ picks: [1], correct_index: 1 });
  await page.getByRole("button", { name: "كمّل", exact: true }).click();
  await expect(page.getByRole("status", { name: "2 / 5" })).toBeVisible();
});

test("revision replaces the draft and rejection keeps it private", async ({ page, childId }) => {
  const run = await draft(page);
  await page.getByRole("button", { name: "بدّل فيها حاجة" }).click();
  await page.getByRole("textbox").fill("shorter");
  await page.getByRole("button", { name: "ابعث التبديل" }).click();
  await expect.poll(async () => (await read(page, run)).draft_version).toBe(2);
  await page.getByRole("button", { name: "ما نحبّهاش" }).click();
  await expect(page.getByRole("button", { name: "حضّر الخطّة" })).toBeVisible();
  expect((await read(page, run)).status).toBe("rejected");
  expect((await read(page, "/children/" + childId + "/stories")).items).toEqual([]);
});

test("synthetic microphone passes through ffmpeg, assessment and caregiver review", async ({ page, childId }) => {
  const practice = "/speech/practice/" + childId;
  await page.goto("/child/speech-practice");
  await page.getByRole("button", { name: "ماء", exact: true }).click();
  const attempt = page.waitForResponse(r => r.url().includes("/attempts?"));
  await page.getByRole("button", { name: "اضغط واحكي" }).click();
  await expect(page.getByText(/نسمع فيك… اضغط/)).toBeVisible();
  const response = await attempt;
  expect(response.status()).toBe(200);
  expect(response.request().headers()["content-type"]).toMatch(/^audio\//);
  expect((await response.json()).data).toMatchObject({ outcome: "other_word", judge: "ai" });
  await expect(page.getByText(/هاذي كلمة أخرى/)).toBeVisible();
  await expect(page.locator("body")).not.toContainText("بيب");
  await page.goto("/parent/speech");
  await unlock(page);
  await expect(page.getByText(/سمع: «بيب»/)).toBeVisible();
  await page.getByRole("button", { name: "إيه قالها" }).click();
  await expect(page.getByText(/الكوتش وافقكم في 0 من 1/)).toBeVisible();
  expect(await read(page, practice + "/review")).toEqual([]);
  expect((await read(page, practice + "/summary")).words).toMatchObject([
    { attempts: 1, recognized: 1, caregiver_confirmed: 1 },
  ]);
});
