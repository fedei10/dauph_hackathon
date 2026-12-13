import { defineConfig, devices } from "@playwright/test";

const gracefulShutdown = { signal: "SIGTERM" as const, timeout: 5000 };

export default defineConfig({
  testDir: "./e2e",
  forbidOnly: true,
  retries: 0,
  workers: 1,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:3310",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    serviceWorkers: "block",
    permissions: ["microphone"],
    launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
  },
  projects: [
    { name: "contracts", testMatch: /contracts\.spec\.ts/ },
    { name: "desktop", use: { ...devices["Desktop Chrome"] }, testMatch: /workflows\.spec\.ts/ },
    { name: "mobile", use: { ...devices["Pixel 5"] }, testMatch: /workflows\.spec\.ts/ },
    { name: "offline", use: { ...devices["Pixel 5"], serviceWorkers: "allow" }, testMatch: /offline\.spec\.ts/ },
  ],
  webServer: [
    { gracefulShutdown, command: "cd ../backend && .venv/bin/python -m tests.browser_server", url: "http://127.0.0.1:8310/api/v1/health" },
    { gracefulShutdown, command: "bash ../quality/web.sh", url: "http://127.0.0.1:3310", timeout: 120_000 },
  ],
});
