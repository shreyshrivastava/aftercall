import { defineConfig } from "@playwright/test";

const TOKEN = "e2e-token";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false, // claims mutate shared API state
  use: { baseURL: "http://localhost:3100", channel: process.env.CI ? undefined : "chrome" },
  webServer: [
    {
      command: "uv run uvicorn aftercall.api.app:create_app --factory --port 8100",
      cwd: "..",
      url: "http://localhost:8100/docs",
      env: { CONSOLE_DEMO: "1", VOICE_DEMO: "1", CONSOLE_TOKEN: TOKEN, PYTHONPATH: "src:." },
      reuseExistingServer: false,
    },
    {
      command: "npm run build && npx next start -p 3100",
      url: "http://localhost:3100",
      env: { API_URL: "http://localhost:8100", CONSOLE_TOKEN: TOKEN },
      timeout: 180_000,
      reuseExistingServer: false,
    },
  ],
});
