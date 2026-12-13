// Optional Chromium component check run by live_pictograms.py. Uses the real API
// with a locally signed test token. The harness replaces Clerk UI, navigation. Approved audio goes through the real API.
const esbuild = require("esbuild");
const { chromium } = require("playwright");
const path = require("path");
async function run() {
  const dir = path.resolve("../frontend");
  const bundle = await esbuild.build({
    absWorkingDir: dir,
    write: false,
    bundle: true,
    jsx: "automatic",
    define: {
      "process.env.NEXT_PUBLIC_API_URL": JSON.stringify(process.env.DEMO_URL),
      "process.env.NODE_ENV": '"production"',
    },
    plugins: [
      {
        name: "test",
        setup(b) {
          b.onResolve({ filter: /^(@clerk\/nextjs|next\/link)$/ }, (args) => ({
            path: args.path,
            namespace: "stub",
          }));
          b.onLoad({ filter: /.*/, namespace: "stub" }, () => ({
            contents:
              'export default "a"; const getToken=async()=>window.token; export function useAuth(){return {userId:"test",getToken}}',
          }));
        },
      },
    ],
    stdin: {
      loader: "tsx",
      resolveDir: dir,
      contents: `
import {createRoot} from "react-dom/client"
import Talk from "./app/child/talk/page"
import Play from "./app/child/play/page"
import Day from "./app/child/day/page"
import Stories from "./app/child/stories/page"
import Report from "./app/parent/report/page"
import {setSpeechToken} from "./lib/speech"
import {update,getApp} from "./lib/store"
import {loadBoard,loadContent,sync} from "./lib/sync"
update({ownerId:"test",child:{gender:"boy",grid:6,loves:[],games:2},remote:{childId:window.child,tiles:{}}})
const root=createRoot(document.getElementById("root"))
const token=async()=>window.token
setSpeechToken(token)
window.sync=()=>sync(token)
window.exercise=()=>getApp().exercises[0]
window.pendingCount=()=>getApp().pendingRounds.length
window.show=(name)=>{const View={Talk,Play,Day,Stories,Report}[name];root.render(<View/>)}
Promise.all([loadBoard(token),loadContent(token)]).then(()=>window.show("Talk"))
`,
    },
  });
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(12000);
    page.on("pageerror", (e) => console.log(e.message));
    await page.route("**/{assets,audio}/**", (route) =>
      route.fulfill({
        path: path.join(dir, "public", new URL(route.request().url()).pathname),
      }),
    );
    page.on("requestfailed", (r) =>
      console.log("Request failed", r.url(), r.failure()),
    );
    await page.route(new URL(process.env.DEMO_URL).origin + "/", (route) =>
      route.fulfill({
        contentType: "text/html",
        body: '<div id="root"></div>',
      }),
    );
    await page.goto(new URL(process.env.DEMO_URL).origin + "/");
    await page.evaluate(
      ([token, child]) => Object.assign(window, { token, child }) && true,
      [process.env.DEMO_AUTH.slice(7), process.env.DEMO_CHILD],
    );
    await page.addScriptTag({ content: bundle.outputFiles[0].text });
    const check = async (n, label) => {
      await page.waitForFunction(
        (n) =>
          [...document.querySelectorAll('img[src^="blob:"]')].filter(
            (x) => x.naturalWidth === 256,
          ).length >= n,
        n,
      );
      console.log(label, n);
    };
    await page.getByText("كلماتي", { exact: true }).click();
    await check(5, "Board");
    await page.getByText("قلب", { exact: true }).click();
    await check(6, "Board and sentence");
    const assert = require("node:assert/strict");
    await page.evaluate(() => window.show("Report"));
    await page.locator("main li").first().waitFor();
    const reportWord = await page.getByText("قلب", { exact: true }).count();
    await check(1, "Weekly report");
    const exercise = await page.evaluate(() => window.exercise());
    const tutor = () =>
      page.evaluate(
        async (url) =>
          (
            await (
              await fetch(url, {
                headers: { Authorization: "Bearer " + window.token },
              })
            ).json()
          ).data,
        process.env.DEMO_URL + "/children/" + process.env.DEMO_CHILD + "/tutor",
      );
    const before = await tutor();
    const speech = [];
    page.on("response", (r) => {
      if (r.ok() && r.url().includes("/speech/")) speech.push(r.url());
    });
    for (const screen of ["Play", "Stories", "Day"]) {
      await page.evaluate((s) => window.show(s), screen);
      if (screen === "Play")
        await page.getByRole("button", { name: "قلب", exact: true }).waitFor();
      if (screen !== "Play")
        await page.getByText("نرسم", { exact: true }).click();
      await check(screen === "Play" ? 2 : screen === "Day" ? 3 : 1, screen);
      if (screen !== "Play") continue;
      const prompt = await page.locator("main > button").first().innerText();
      // Simulate a failed upload of the first round. Reconnect and flush its latest state.
      const sessions = "**/exercise-sessions";
      await page.route(sessions, (route) =>
        route.fulfill({ status: 503, json: { message: "offline" } }),
      );
      await page.getByRole("button", { name: "نجمة", exact: true }).click();
      await page.getByRole("button", { name: "قلب", exact: true }).click();
      await page.getByText("كمّل", { exact: true }).click();
      assert.equal(await page.evaluate(() => window.pendingCount()), 1);
      await page.unroute(sessions);
      for (let i = 1; i < 5; i++) {
        const question = await page
          .locator("main > button")
          .first()
          .innerText();
        const label = question.match(/«(.+?)»/)[1];
        await page.getByRole("button", { name: label, exact: true }).click();
        await page.getByText("كمّل", { exact: true }).click();
      }
      await page.getByText("برافو!", { exact: true }).waitFor();
      await page.evaluate(() => window.sync());
      assert.equal(await page.evaluate(() => window.pendingCount()), 0);
      const after = await tutor();
      const results = {
        reportWord,
        prompt: prompt.trim(),
        audio: speech.some((url) =>
          url.endsWith("/speech/" + exercise.audio_id),
        ),
        rounds: after.attempts - before.attempts,
        completed: after.completed - before.completed,
        hints: after.hints - before.hints,
      };
      console.log(results);
      assert.deepEqual(results, {
        reportWord: 1,
        prompt: exercise.instruction,
        audio: true,
        rounds: 5,
        completed: 5,
        hints: 1,
      });
    }
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
