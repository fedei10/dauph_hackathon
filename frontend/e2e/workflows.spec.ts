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

test("live coach models the target again after a different word and cancels skipped recordings", async ({ page, childId }) => {
  const practice = "/speech/practice/" + childId;
  const attempts: string[] = [];
  page.on("request", r => {
    if (r.method() === "POST" && r.url().includes(practice + "/attempts?")) attempts.push(r.url());
  });
  await page.addInitScript(() => {
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      this.addEventListener("playing", () => {
        const key = this.src.includes("/audio/fahm/") ? "lastEffect" : "lastClip";
        document.body.dataset[key] = this.src;
      }, { once: true });
      return play.call(this);
    };
  });
  await page.goto("/child/speech-practice");
  await page.getByRole("link", { name: /نحكي مع فهم/ }).click();
  await page.getByRole("button", { name: "نبدأو" }).click();
  const speak = page.getByRole("button", { name: "نحكي", exact: true });
  const first = await page.getByRole("button", { name: /اسمع الكلمة/ }).innerText();
  await expect(page.locator("body")).toHaveAttribute("data-last-clip", /.+/);
  await expect(page.locator("body")).toHaveAttribute("data-last-effect", /activity_start[.]mp3$/);
  const clip = await page.locator("body").getAttribute("data-last-clip");
  await speak.click();
  await page.evaluate(() => delete document.body.dataset.lastClip);
  await expect(page.getByRole("status")).toContainText("هاذي كلمة أخرى", { timeout: 12000 });
  await expect(page.locator("body")).toHaveAttribute("data-last-effect", /try_again[.]mp3$/);
  await expect(page.locator("body")).toHaveAttribute("data-last-clip", clip!);
  await expect(page.locator("body")).not.toContainText("بيب");
  await page.getByRole("button", { name: "نعاود", exact: true }).click();
  await expect(page.getByText("نسمع فيك…")).toBeVisible();
  await page.getByRole("button", { name: "نعدّي" }).click();
  await expect(page.getByText("كلمة 2 من 3")).toBeVisible();
  await expect(page.locator("body")).toHaveAttribute("data-last-effect", /next[.]mp3$/);
  await expect(page.getByRole("button", { name: /اسمع الكلمة/ })).not.toHaveText(first);
  expect(attempts).toHaveLength(1);
  expect(new URL(attempts[0]).searchParams.get("target")).toBe(first);
  expect((await read(page, practice + "/summary")).words).toMatchObject([{ attempts: 1 }]);
});

test("Fahm speaks during word previews and practice, then returns to rest", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("fahm.v1", JSON.stringify({
      v: 1,
      child: { name: "Synthetic", gender: "boy", games: 2, grid: 24, motion: true, loves: [] },
    }));
  });
  // Keep the profile local: background sync would create a server child mid-visit, which
  // remounts the screen and swaps its words under the click.
  await page.route("**/api/v1/children", (r) => r.request().method() === "POST" ? r.abort("aborted") : r.continue());
  await page.goto("/child/live-coach");
  const mascot = page.locator('main img[src*="/mascots/fahm/"]');
  await page.getByRole("button", { name: "ماء", exact: true }).click();
  await expect(mascot).toHaveAttribute("src", /speak\.svg$/);
  await expect(mascot).toHaveAttribute("src", /hello\.svg$/);
  await page.getByRole("button", { name: "نبدأو" }).click();
  await expect(mascot).toHaveAttribute("src", /speak\.svg$/);
  await expect(mascot).toHaveAttribute("src", /hello\.svg$/);
  await expect(page.getByRole("button", { name: "نحكي", exact: true })).toHaveCount(0);
});

test("live coach covers three words in three minutes even with the mic denied", async ({ page, childId }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new DOMException("Denied", "NotAllowedError"); };
  });
  await page.clock.install();
  await page.goto("/child/live-coach");
  await page.getByRole("button", { name: "نبدأو" }).click();
  await page.getByRole("button", { name: "نحكي", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("الميكرو مسكّر");
  const words = new Set<string>();
  for (const i of [1, 2, 3]) {
    await expect(page.getByText(`كلمة ${i} من 3`)).toBeVisible();
    words.add(await page.getByRole("button", { name: /اسمع الكلمة/ }).innerText());
    await page.getByRole("button", { name: "نسمع", exact: true }).click();
    await page.clock.fastForward(60_000);
  }
  expect(words.size).toBe(3);
  await expect(page.getByText("كمّلت! يعطيك الصحّة")).toBeVisible();
  expect((await read(page, "/speech/practice/" + childId + "/summary")).words).toEqual([]);
});

test("child home exposes the microphone and three-minute coach as separate activities", async ({ page, childId }) => {
  await page.goto("/child");
  const practice = page.getByRole("link", { name: /نتعلّم نحكي/ });
  const coach = page.getByRole("link", { name: /نحكي مع فهم/ });
  await expect(practice).toBeInViewport();
  await expect(coach).toBeInViewport();
  await practice.click();
  await page.getByRole("button", { name: "ماء", exact: true }).click();
  await expect(page.getByRole("button", { name: "اضغط واحكي" })).toBeVisible();
  await page.getByRole("link", { name: "الدار" }).click();
  await coach.click();
  await expect(page.getByText("٣ كلمات في ٣ دقايق")).toBeVisible();
  expect((await read(page, "/speech/practice/" + childId + "/summary")).words).toEqual([]);
});

for (const activity of ["speech-practice", "live-coach"]) {
  test(`local ${activity} records and plays back without sending audio`, async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem("fahm.v1", JSON.stringify({
        v: 1, ownerId: "different-caregiver",
        child: { name: "Synthetic", gender: "girl", games: 2, grid: 24, motion: false, loves: [] },
      }));
      const play = HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play = function () {
        this.addEventListener("playing", () => {
          if (this.src.startsWith("blob:")) document.body.dataset.playedMine = "yes";
        }, { once: true });
        return play.call(this);
      };
    });
    let uploads = 0;
    page.on("request", r => { if (r.method() === "POST" && r.url().includes("/speech/")) uploads++; });
    await page.goto("/child/" + activity);
    const coached = activity === "live-coach";
    await page.getByRole("button", { name: coached ? "نبدأو" : "ماء", exact: true }).click();
    const mic = page.getByRole("button", { name: coached ? "سجّل صوتي" : "اضغط واحكي" });
    await expect(mic).toBeVisible();
    await mic.click();
    await expect(page.getByText(/نسمع فيك/)).toBeVisible();
    await expect(page.getByRole("button", { name: "اسمع صوتي" })).toBeVisible({ timeout: 8000 });
    await page.getByRole("button", { name: "اسمع صوتي" }).click();
    await expect(page.locator("body")).toHaveAttribute("data-played-mine", "yes");
    expect(uploads).toBe(0);
    await expect(page.getByText("برافو! قلتها")).toHaveCount(0);
  });
}

test("changing words cancels the previous microphone attempt", async ({ page, childId }) => {
  await page.addInitScript(() => {
    const start = MediaRecorder.prototype.start;
    MediaRecorder.prototype.start = function () {
      this.addEventListener("stop", () => { document.body.dataset.recStopped = "yes"; });
      start.call(this);
    };
  });
  let posts = 0;
  page.on("request", r => { if (r.url().includes("/attempts?") && r.method() === "POST") posts++; });
  await page.goto("/child/speech-practice");
  await page.getByRole("button", { name: "ماء", exact: true }).click();
  await page.getByRole("button", { name: "اضغط واحكي" }).click();
  await expect(page.getByText(/نسمع فيك… اضغط/)).toBeVisible();
  await page.getByRole("button", { name: "نعدّي" }).click();
  await expect(page.getByRole("button", { name: "اضغط واحكي" })).toBeVisible();
  await expect(page.locator("body")).toHaveAttribute("data-rec-stopped", "yes", { timeout: 2000 });
  expect(posts).toBe(0);
  await expect(page.getByRole("button", { name: "اسمع الكلمة" }).first()).not.toHaveText("ماء");
  expect((await read(page, "/speech/practice/" + childId + "/summary")).words).toEqual([]);
});

test("hands-free coach listens after speaking, models a mismatch and lets the child stop", async ({ page, childId }) => {
  const practice = "/speech/practice/" + childId;
  await page.goto("/child/live-coach");
  const start = page.getByRole("button", { name: "نبدأو بالميكرو" });
  await expect(page.getByRole("heading", { name: "نحكي مع فهم" })).toBeVisible();
  await expect(start).toHaveCount(0);
  await page.getByRole("link", { name: /موافقة الولي/ }).click();
  await unlock(page);
  const handoff = page.getByRole("slider", { name: "عدّي التليفون للصغير" });
  await expect(handoff).toBeDisabled();
  await page.getByRole("checkbox", { name: /نوافق/ }).click();
  await expect(handoff).toBeEnabled();
  await handoff.press("End");
  await expect(start).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("fahm.adult"))).toBeNull();
  expect((await read(page, practice + "/summary")).words).toEqual([]);
  await start.click();
  await expect(page.getByRole("status")).toContainText("نسمع فيك", { timeout: 8000 });
  await expect(page.getByRole("status")).toContainText("هاذي كلمة أخرى", { timeout: 12000 });
  await expect(page.getByRole("status")).toContainText("نسمع فيك", { timeout: 8000 });
  await page.getByRole("button", { name: "سكّر الميكرو" }).click();
  await expect(page.getByRole("button", { name: "نعاود", exact: true })).toBeVisible();
  expect((await read(page, practice + "/summary")).words).toMatchObject([{ attempts: 1 }]);
  await page.reload();
  await expect(page.getByRole("link", { name: /موافقة الولي/ })).toBeVisible();
  await expect(start).toHaveCount(0);
  await page.goto("/parent/speech");
  await expect(page.getByText("اكتب الكود متاعك")).toBeVisible();
});

test("first account sync keeps the current coach round and enables checking", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("fahm.v1", JSON.stringify({
      v: 1, ownerId: "user_test_caregiver",
      child: { name: "Synthetic", gender: "boy", games: 2, grid: 24, motion: false, loves: [] },
    }));
  });
  let resume!: () => void;
  const gate = new Promise<void>(resolve => { resume = resolve; });
  await page.route("**/api/v1/children", async route => {
    if (route.request().method() === "POST") await gate;
    await route.continue();
  });
  await page.goto("/child/live-coach");
  await page.getByRole("button", { name: "نبدأو", exact: true }).click();
  await expect(page.getByRole("timer")).toBeVisible();
  const synced = page.waitForResponse(r => r.url().includes("/speech/practice/"));
  resume();
  await synced;
  await expect(page.getByRole("button", { name: "نحكي", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "اسمع الكلمة ماء" })).toBeVisible();
});

test("leaving a live recording spends consent even when Next preserves the page", async ({ page, childId }) => {
  await page.goto("/parent/speech");
  await unlock(page);
  await page.getByRole("checkbox", { name: /نوافق/ }).click();
  const slider = page.getByRole("slider", { name: "عدّي التليفون للصغير" });
  await slider.scrollIntoViewIfNeeded();
  const box = (await slider.boundingBox())!;
  await page.mouse.move(box.x + box.width - 10, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x, box.y + box.height / 2, { steps: 20 });
  await page.mouse.up();
  await page.getByRole("button", { name: "نبدأو بالميكرو" }).click();
  await expect(page.getByRole("status")).toContainText("نسمع فيك", { timeout: 8000 });
  await page.getByRole("link", { name: "نتعلّم نحكي" }).click();
  await page.getByRole("link", { name: /نحكي مع فهم/ }).click();
  await expect(page.getByRole("button", { name: "نبدأو", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "سكّر الميكرو" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "نبدأو بالميكرو" })).toHaveCount(0);
  expect((await read(page, "/speech/practice/" + childId + "/summary")).words).toEqual([]);
});

async function confirmSetupPin(page: Page) {
  // Resume a new profile immediately before the parent creates their PIN.
  await page.addInitScript(() => {
    if (localStorage.getItem("fahm.v1")) return;
    localStorage.setItem("fahm.v1", JSON.stringify({
      v: 1,
      draft: {
        step: 9, name: "Synthetic", gender: "boy", guardian: "mother", birthYear: 2020,
        health: { conditions: [], conditionOther: "", difficulties: [], allergy: "" },
      },
    }));
    navigator.mediaDevices.getUserMedia = async () => {
      document.body.dataset.micRequested = "yes";
      throw new DOMException("Unexpected request", "NotAllowedError");
    };
  });
  await page.goto("/setup");
  await expect(page.getByRole("checkbox", { name: /نوافق/ })).toHaveCount(0);
  for (const digit of "3846") await page.getByRole("button", { name: digit, exact: true }).click();
  await expect(page.getByText("عاود اكتب نفس الكود")).toBeVisible();
  for (const digit of "3846") await page.getByRole("button", { name: digit, exact: true }).click();
}

test("onboarding consent is optional and skipping keeps hands-free mode off", async ({ page }) => {
  await confirmSetupPin(page);
  const consent = page.getByRole("checkbox", { name: /نوافق/ });
  await expect(consent).toBeVisible();
  await expect(consent).not.toBeChecked();
  const slide = page.getByRole("slider", { name: "عدّي التليفون للصغير" });
  await expect(slide).toBeDisabled();
  await consent.click();
  await expect(slide).toBeEnabled();
  await consent.click();
  await expect(slide).toBeDisabled();
  await page.getByRole("button", { name: "كمّل من غير الميكرو" }).click();
  await page.getByRole("button", { name: /حلّ لوحة/ }).click();
  await page.getByRole("link", { name: /نحكي مع فهم/ }).click();
  await expect(page.getByRole("link", { name: /موافقة الولي/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "نبدأو بالميكرو" })).toHaveCount(0);
  await expect(page.locator("body")).not.toHaveAttribute("data-mic-requested", "yes");
});

test("onboarding approves the first coach session once after the child syncs", async ({ page }) => {
  let resume!: () => void;
  const gate = new Promise<void>(resolve => { resume = resolve; });
  await page.route("**/api/v1/children", async route => {
    if (route.request().method() === "POST") await gate;
    await route.continue();
  });
  try {
    await confirmSetupPin(page);
    await page.getByRole("checkbox", { name: /نوافق/ }).click({ timeout: 5000 });
    await expect(page.getByRole("slider")).toBeDisabled();
  } finally {
    resume();
  }
  const slide = page.getByRole("slider", { name: "عدّي التليفون للصغير" });
  await expect(slide).toBeEnabled();
  await slide.press("End");
  await expect(page.getByRole("button", { name: "نبدأو بالميكرو" })).toBeVisible();
  await expect(page.locator("body")).not.toHaveAttribute("data-mic-requested", "yes");
  expect(await page.evaluate(() => sessionStorage.getItem("fahm.adult"))).toBeNull();
  await page.goto("/setup");
  await expect(page).toHaveURL(/\/child$/);
  await expect(page.getByRole("checkbox", { name: /نوافق/ })).toHaveCount(0);
});
