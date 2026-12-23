import { defineConfig, devices } from '@playwright/test'

// PW_PORT runs the suite on another port, so it can run while the app is open on 5173.
const port = Number(process.env.PW_PORT ?? 5173)
const url = `http://localhost:${port}`

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  reporter: 'list',
  use: {
    baseURL: url,
    ...devices['Desktop Chrome'],
    headless: true,
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `npx vite --port ${port} --strictPort --mode fixtures`,
    url,
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
