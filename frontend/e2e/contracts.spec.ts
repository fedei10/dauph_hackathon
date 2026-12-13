import { expect, test } from "@playwright/test";
import { api } from "../lib/api";

const id = "00000000-0000-4000-8000-000000000001";
const run = { run_id: id, status: "queued", plan: null, draft_version: null, error: null };
const speech = "/speech/practice/" + id;
for (const [label, path, data] of [
  ["invalid status", "/agents/plan", { ...run, status: "oops" }],
  ["missing draft", "/agents/runs/" + id, { ...run, status: "awaiting_approval" }],
  ["invalid decision", "/agents/runs/" + id + "/approve", { ...run, run_id: 9 }],
  ["unknown outcome", speech + "/attempts?target=test", { outcome: "approved" }],
  ["bad target", speech, [{ label: false }]],
  ["missing review ID", speech + "/review", [{ label: "test" }]],
  ["malformed progress", speech + "/summary", { words: [] }],
  ["inconsistent envelope", "/children", null],
] as const) {
  test("reject " + label, async () => {
    const original = globalThis.fetch;
    try {
      globalThis.fetch = async () => Response.json({ code: data === null ? 201 : 200, message: "OK", data });
      await expect(api(async () => "synthetic-caregiver", path)).rejects.toMatchObject({
        status: 502, message: "Invalid API response",
      });
    } finally {
      globalThis.fetch = original;
    }
  });
}

test("binary content cannot substitute for a JSON decision", async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response("synthetic", { headers: { "Content-Type": "audio/mpeg" } });
    await expect(api(async () => "synthetic-caregiver", "/agents/plan")).rejects.toMatchObject({
      status: 502, message: "Invalid API response",
    });
  } finally {
    globalThis.fetch = original;
  }
});
