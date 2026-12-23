import { copyFileSync, existsSync, mkdtempSync, realpathSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { isAbsolute, join, relative, resolve } from 'node:path'
import { defineConfig, devices } from '@playwright/test'

// The walk over the organisers' data: the demo situations and the two merchant views, each clicked through as a signed-in user in engine mode.
// It approves and exports, which writes the store, so it never runs on the store it is given: the file named by
// MRA_WALK_STORE_SOURCE is copied into a private folder and the API is started on the copy (MRA_DB_PATH).
//
//   MRA_DATA_DIR=<the organisers' data package>  MRA_WALK_STORE_SOURCE=<a store file made on that data>  npm run test:walk
//
// MRA_WALK_NO_MODEL=1 says that the store holds no answer of the model, only the rules' own reading stored by
// `mra agent rules-only`; the walk then expects every case to say so.
//
// Without both variables, or when the folder or the file is not there, no server is started and every test is skipped
// with its reason. The API is on port 8000 and the Vite server on port 5173, like the smoke, so run it alone.
//
// Playwright keeps no screenshot, trace or video. A failing test still writes an `error-context.md` (an ARIA snapshot of
// the page, which here is text derived from the data) into the output folder, so the folder is inside a private one
// (random name, mode 0700) under the temp directory, removed when the run ends.
const frontend = resolve(import.meta.dirname, '..', '..')
const dataDir = process.env.MRA_DATA_DIR ?? ''
const source = process.env.MRA_WALK_STORE_SOURCE ?? ''
const missing: string[] = []
if (!dataDir || !existsSync(dataDir)) missing.push("MRA_DATA_DIR (a folder with the organisers' data)")
if (!source || !existsSync(source)) missing.push('MRA_WALK_STORE_SOURCE (a store file made on that data)')
const ready = missing.length === 0

// The main process always makes its own private folder and ignores any MRA_WALK_ROOT it was started with, so a value
// left in the environment can never point the run (or the removal at its end) at a folder that is not its own. The
// workers, which load this file again, take the folder the main process handed them through the same variable.
const isMain = process.env.TEST_WORKER_INDEX === undefined
const privateRoot = isMain ? mkdtempSync(join(tmpdir(), 'mra-walk-')) : (process.env.MRA_WALK_ROOT ?? '')
if (!privateRoot) throw new Error('the walk worker was started without the private folder of its main process')
process.env.MRA_WALK_ROOT = privateRoot
const outputDir = join(privateRoot, 'results')
const storeCopy = join(privateRoot, 'store.sqlite3')
if (isMain) {
  process.on('exit', () => rmSync(privateRoot, { recursive: true, force: true }))
  if (ready) {
    // The walk writes the store it runs on, so it must be a copy, and the copy must be a file of its own.
    const real = (path: string) => (existsSync(path) ? realpathSync(path) : resolve(path))
    const inside = relative(real(privateRoot), real(source))
    if (real(storeCopy) === real(source)) throw new Error('the store copy would be the source store; the walk will not write the source')
    if (inside !== '' && !inside.startsWith('..') && !isAbsolute(inside)) {
      throw new Error('the source store is inside the private folder of the walk; the walk will not remove or write it')
    }
    copyFileSync(source, storeCopy)
  }
}
process.env.MRA_WALK_SKIP_REASON = ready ? '' : `the walk needs ${missing.join(' and ')}`

export default defineConfig({
  testDir: resolve(frontend, 'e2e-walk'),
  outputDir,
  fullyParallel: false,
  workers: 1,
  reporter: 'list',
  timeout: 180_000,
  use: {
    baseURL: 'http://localhost:5173',
    ...devices['Desktop Chrome'],
    viewport: { width: 1440, height: 900 },
    headless: true,
    screenshot: 'off',
    trace: 'off',
    video: 'off',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } }],
  webServer: ready
    ? [
        {
          command: 'uv run --project ../backend mra serve --port 8000',
          cwd: frontend,
          url: 'http://127.0.0.1:8000/api/meta',
          reuseExistingServer: false,
          timeout: 300_000,
          env: { ...(process.env as Record<string, string>), MRA_DATA_DIR: dataDir, MRA_DB_PATH: storeCopy },
        },
        { command: 'npm run dev', cwd: frontend, url: 'http://localhost:5173', reuseExistingServer: false, timeout: 60_000 },
      ]
    : [],
})
