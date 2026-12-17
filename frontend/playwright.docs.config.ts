import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { defineConfig, devices } from '@playwright/test'

// The retake of the pictures in docs/design/images: the real API on port 8000 in engine mode over the small invented
// data set (backend/tests/fixtures/mini), with a store of its own, and the Vite dev server on port 5173, which
// proxies /api to it. The journeys approve and export, which writes the store, so the store is a new file in a
// private folder (random name, mode 0700) under the temp directory. The main process always makes that folder
// itself and never trusts a value in the environment; the workers, which load this file again, are handed the main
// process's folder through MRA_DOCS_ROOT. The folder is removed when the run ends.
//
// Playwright keeps no screenshot, trace or video of its own: the spec writes the pictures it is asked for.
const isMain = process.env.TEST_WORKER_INDEX === undefined
const privateRoot = isMain ? mkdtempSync(join(tmpdir(), 'mra-docs-')) : (process.env.MRA_DOCS_ROOT ?? '')
if (!privateRoot) throw new Error('the docs worker was started without the private folder of its main process')
process.env.MRA_DOCS_ROOT = privateRoot
if (isMain) process.on('exit', () => rmSync(privateRoot, { recursive: true, force: true }))

const frontend = import.meta.dirname
const dataDir = resolve(frontend, '..', 'backend', 'tests', 'fixtures', 'mini')
const dbPath = join(privateRoot, 'store.sqlite3')
// The spec reads these two to create the proposals on the new store.
process.env.MRA_DATA_DIR = dataDir
process.env.MRA_DB_PATH = dbPath

export default defineConfig({
  testDir: './e2e-docs',
  outputDir: join(privateRoot, 'results'),
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  timeout: 300_000,
  use: {
    baseURL: 'http://localhost:5173',
    ...devices['Desktop Chrome'],
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    headless: true,
    screenshot: 'off',
    trace: 'off',
    video: 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 } }],
  webServer: [
    {
      command: 'uv run --project ../backend mra serve --port 8000',
      cwd: frontend,
      url: 'http://127.0.0.1:8000/api/meta',
      reuseExistingServer: false,
      timeout: 180_000,
      env: { ...(process.env as Record<string, string>), MRA_DATA_DIR: dataDir, MRA_DB_PATH: dbPath },
    },
    { command: 'npm run dev', cwd: frontend, url: 'http://localhost:5173', reuseExistingServer: false, timeout: 60_000 },
  ],
})
