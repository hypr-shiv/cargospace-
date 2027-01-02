import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5173",
    ...devices["Pixel 7"],
    viewport: { width: 390, height: 844 },
    trace: "on-first-retry",
  },
});
