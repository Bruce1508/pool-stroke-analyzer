import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  forbidOnly: !!process.env.CI,
  use: { baseURL: "http://localhost:4173", ...devices["Pixel 7"] },
  webServer: { command: "npm run preview", url: "http://localhost:4173", reuseExistingServer: false, timeout: 60_000 },
});
