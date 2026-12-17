import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig, devices } from '@playwright/test'

// The end-to-end smoke: the real API on port 8000 and the Vite dev server on port 5173, which proxies /api to it.
// The API inherits the environment: sample mode when MRA_DATA_DIR is unset or empty, engine mode when it is set
// in the environment or in the root `.env` file (the API reads that file).
//
// Playwright keeps no screenshot, trace or video here. When a test fails it still writes an `error-context.md`
// (an ARIA snapshot of the page, which in engine mode is text derived from the data) into the output folder.
// That folder is therefore inside a private one (random name, mode 0700) under the temp directory, outside the
// repository, and the private folder is removed when the run ends. Playwright clears and recreates the output
// folder itself with the default mode, so the privacy comes from the folder around it. The variable hands the
// same folder to the workers, which load this file again. The main process always makes its own folder and never
// trusts one it was handed in the environment; only a worker (which has a worker index) takes the main's folder.
const isMain = process.env.TEST_WORKER_INDEX === undefined
const privateRoot = isMain ? mkdtempSync(join(tmpdir(), 'mra-smoke-')) : (process.env.MRA_SMOKE_OUTPUT_DIR ?? '')
if (!privateRoot) throw new Error('the smoke worker was started without the private folder of its main process')
process.env.MRA_SMOKE_OUTPUT_DIR = privateRoot
const outputDir = join(privateRoot, 'results')
// Workers must not remove the folder under the main process.
if (isMain) {
  process.on('exit', () => rmSync(privateRoot, { recursive: true, force: true }))
}

export default defineConfig({
  testDir: './e2e-smoke',
  outputDir,
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  timeout: 120_000,
  use: {
    baseURL: 'http://localhost:5173',
    ...devices['Desktop Chrome'],
    headless: true,
    screenshot: 'off',
    trace: 'off',
    video: 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'uv run --project ../backend mra serve --port 8000',
      url: 'http://127.0.0.1:8000/api/meta',
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:5173',
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
})
