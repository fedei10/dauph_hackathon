import { defineConfig } from "@playwright/test";

const publishable = process.env.FAHM_CLERK_TEST_PUBLISHABLE_KEY;
const secret = process.env.FAHM_CLERK_TEST_SECRET_KEY;
if (!publishable?.startsWith("pk_test_") || !secret?.startsWith("sk_test_")) {
  throw new Error("The isolated Clerk smoke test requires explicit Fahm development keys");
}
export default defineConfig({
  testDir: "./clerk-smoke",
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3311",
    trace: "off", screenshot: "off", video: "off", serviceWorkers: "block",
  },
  webServer: {
    command: "node_modules/.bin/next dev -H 127.0.0.1 -p 3311",
    url: "http://127.0.0.1:3311",
    env: {
      NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY: publishable,
      CLERK_SECRET_KEY: secret,
      NEXT_PUBLIC_API_URL: "http://127.0.0.1:8310/api/v1",
      NEXT_TELEMETRY_DISABLED: "1",
    },
  },
});
