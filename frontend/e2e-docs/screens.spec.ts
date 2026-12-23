// Retakes the pictures of docs/design/images: one screenshot per built screen, and one per step of the four journeys and
// the edge case, on the small invented data set (backend/tests/fixtures/mini) in engine mode, at 1440 x 900, scale 1.
// A screen whose point sits lower is taken in a taller window (`tall`), and the letter is taken on its own.
// Every picture is English unless its name says `vi`. Only the demo users of the three invented businesses (MCH-A, MCH-B
// and MCH-C) sign in, so no picture comes from the organisers' data.
//
// Run it with `npm --prefix frontend run shots:docs`. The config gives the API a new store, so the approvals and
// exports of the journeys are made on it and a retake gives the same pictures. The proposals do not exist in a new
// store, so the run first creates them with `mra proposals create`, as the README says. It then stores the
// rules-only stand-in investigation of every exception order (see STAND_IN), so that the AI investigation tab shows
// what the product shows when no live answer can be given.
import { execFileSync } from 'node:child_process'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, test, type Locator, type Page } from '@playwright/test'

const IMAGES = resolve(import.meta.dirname, '..', '..', 'docs', 'design', 'images')
const BACKEND = resolve(import.meta.dirname, '..', '..', 'backend')
const dataDir = process.env.MRA_DATA_DIR ?? ''
const dbPath = process.env.MRA_DB_PATH ?? ''

// The backend's own case runner with no model client: `run_case(..., client=None)` makes no live run and writes the
// rules-only stand-in from the rules' facts; the checker checks it and the store keeps it, as a batch run would. No
// model is asked. It refuses any data set but the invented one.
const STAND_IN = `
import sys
from pathlib import Path
from mra.batch.case import run_case
from mra.batch.run import AGENT_ACTOR, select_orders
from mra.batch.stored import new_case
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_identity, run_merchant
from mra.core.policy import decide
from mra.workflow import WorkflowStore

dataset = load_dataset(Path(sys.argv[1]))
if set(dataset.merchant_ids()) != {"MCH-A", "MCH-B", "MCH-C"}:
    sys.exit("not the invented data set")
run_id = run_identity(dataset.manifest_digest, DEFAULT_PARAMS)
with WorkflowStore(Path(sys.argv[2])) as store:
    for merchant_id in sorted(dataset.merchant_ids()):
        scope = dataset.scope(merchant_id)
        run = run_merchant(scope, DEFAULT_PARAMS)
        for order_id in select_orders(run, None):
            case = run_case(run, scope, order_id, client=None)
            store.record_case(merchant_id, new_case(case, decide(run, order_id, DEFAULT_PARAMS), run_id, {}), AGENT_ACTOR)
`

test.describe.configure({ mode: 'serial' })

test.beforeAll(() => {
  mkdirSync(IMAGES, { recursive: true })
  // No step of the retake may reach a model: the key is not passed on.
  const env = { ...process.env }
  delete env.ANTHROPIC_API_KEY
  execFileSync('uv', ['run', '--project', BACKEND, 'mra', 'proposals', 'create', '--data', dataDir, '--db', dbPath], { stdio: 'pipe', env })
  execFileSync('uv', ['run', '--project', BACKEND, 'python', '-c', STAND_IN, dataDir, dbPath], { stdio: 'pipe', env })
})

test.beforeEach(async ({ request }) => {
  const meta = (await (await request.get('/api/meta')).json()) as { dataSource: string }
  expect(meta.dataSource, 'the API must be in engine mode over the invented data set').toBe('ENGINE')
  const users = (await (await request.get('/api/demo-users')).json()) as { data: { userId: string }[] }
  const ids = new Set(users.data.map((u) => u.userId))
  expect(ids.has('DEMO-OWNER-MCH-A') && ids.has('DEMO-OWNER-MCH-B') && ids.has('DEMO-ACCOUNTANT-MCH-C'), 'the invented data set is behind the API').toBe(true)
})

/** Waits for the screen to settle, then writes `docs/design/images/<name>.png`: the top of the page, or the page from
 * the heading named, or down to the element given. */
async function shot(page: Page, name: string, from?: string | Locator): Promise<void> {
  if (typeof from === 'string') await main(page).getByRole('heading', { name: from }).evaluate((e) => e.scrollIntoView({ block: 'start' }))
  else if (from) await from.evaluate((e) => e.scrollIntoView({ block: 'end' }))
  else await main(page).evaluate((e) => (e.scrollTop = 0))
  await page.waitForLoadState('networkidle')
  // No loading bar is left: a picture shows the data.
  await expect(main(page).locator('.skeleton-bar')).toHaveCount(0)
  await page.mouse.move(0, 0)
  await page.waitForTimeout(400)
  // Every finite animation has ended, or at most two seconds have passed (a paused animation never ends).
  await page.evaluate(() =>
    Promise.race([
      Promise.all(document.getAnimations().filter((a) => a.effect?.getTiming().iterations !== Infinity).map((a) => a.finished.catch(() => undefined))),
      new Promise((done) => setTimeout(done, 2000)),
    ]),
  )
  await page.screenshot({ path: resolve(IMAGES, `${name}.png`) })
}

const main = (page: Page) => page.getByRole('main')

/** The window's height for the pictures that follow; the width stays 1440. */
const tall = (page: Page, height = 900) => page.setViewportSize({ width: 1440, height })

/** Sets the language: before sign-in the chooser has no switch, so the stored choice is set and the page reloaded;
 * once signed in, through the Settings dialog. */
async function setLanguage(page: Page, to: 'en' | 'vi'): Promise<void> {
  if ((await page.locator('html').getAttribute('lang')) === to) return
  if ((await accountButton(page).count()) === 0) {
    await page.evaluate((lang) => localStorage.setItem('revia.language', lang), to)
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', to)
    return
  }
  const from = to === 'en' ? { settings: 'Cài đặt', close: 'Close settings' } : { settings: 'Settings', close: 'Đóng cài đặt' }
  await pressAccountItem(page, from.settings)
  const dialog = page.locator('dialog[open]')
  await dialog.getByRole('radio', { name: to === 'en' ? 'English' : 'Tiếng Việt' }).check({ force: true })
  await dialog.getByRole('button', { name: from.close }).click()
  await expect(dialog).toHaveCount(0)
}

const english = (page: Page) => setLanguage(page, 'en')
const vietnamese = (page: Page) => setLanguage(page, 'vi')

/** The chooser, switched to English, then signed in as the named invented user. */
async function signIn(page: Page, displayName: string): Promise<void> {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await english(page)
  // A row shows the role, so the account is found by searching for its name.
  await page.getByRole('searchbox').fill(displayName)
  // The list fades to the one matching account; click it once the others have gone.
  await expect(page.getByRole('button', { name: /^Sign in: / })).toHaveCount(1)
  await page.getByRole('button', { name: /^Sign in: / }).click()
  await expect(accountButton(page)).toBeVisible()
}

/** The account button: the side bar's foot, or the bank bar. It opens the menu with Settings and Sign out. */
const accountButton = (page: Page) => page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first()

async function pressAccountItem(page: Page, name: string): Promise<void> {
  await accountButton(page).click()
  await page.getByRole('menu').getByRole('menuitem', { name, exact: true }).click()
}

async function signOut(page: Page): Promise<void> {
  await pressAccountItem(page, 'Sign out')
  await page.getByRole('dialog').getByRole('button', { name: 'Sign out', exact: true }).click()
  await expect(page.getByRole('button', { name: /^Sign in: / }).first()).toBeVisible()
}

async function goTo(page: Page, entry: string): Promise<void> {
  await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${entry}`) }).click()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
}

async function tab(page: Page, name: string | RegExp): Promise<void> {
  const t = page.getByRole('tab', { name })
  await t.first().click()
  await expect(t.first()).toHaveAttribute('aria-selected', 'true')
}

/** Opens a case from the work list, by the order code, which is a link. */
async function openCase(page: Page, orderId: string): Promise<void> {
  await goTo(page, 'To do')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await main(page).getByRole('link', { name: orderId, exact: true }).first().click()
  await expect(page.getByRole('heading', { level: 1, name: new RegExp(orderId) })).toBeVisible()
  await expect(page.getByRole('tab', { name: 'Summary' })).toBeVisible()
}

/** Approve in the rail of the open case, and confirm in the dialog. */
async function approve(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Approve', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: /^Confirm approval/ }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
}

/** Approve from the Proposals list as the second approver or the other person. */
async function approveFromProposals(page: Page, orderId: string): Promise<void> {
  await goTo(page, 'Proposals')
  const row = main(page).getByRole('row').filter({ hasText: orderId }).first()
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: /^Approve/ }).click()
  await page.getByRole('button', { name: /^Confirm approval/ }).click()
  await expect(main(page).getByRole('row').filter({ hasText: orderId })).toHaveCount(0)
  // Below 1620 px the proposal opens as a sheet over the list; close it so the side bar can be used again.
  const backdrop = page.locator('[data-panel-backdrop]')
  if (await backdrop.isVisible()) {
    await backdrop.click({ position: { x: 10, y: 400 } })
    await expect(backdrop).toBeHidden()
  }
}

/** The Proposal tab of an approved case, opened from the Proposals list. */
async function openApproved(page: Page, orderId: string): Promise<void> {
  await tab(page, /^All/)
  await page.getByRole('combobox').selectOption('APPROVED')
  await main(page).getByRole('row').filter({ hasText: orderId }).first().getByRole('button', { name: /^Open case/ }).click()
  await expect(page.getByRole('heading', { level: 1, name: new RegExp(orderId) })).toBeVisible()
  await tab(page, 'Proposal')
}

test('the screens of the working journey, as Owner MCH-A', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await english(page)
  await expect(page.getByRole('button', { name: /^Sign in: / }).first()).toBeVisible()
  await shot(page, 'shot-sign-in-en')
  await page.getByRole('searchbox').fill('Owner MCH-A')
  await expect(page.getByRole('button', { name: /^Sign in: / })).toHaveCount(1)
  await page.getByRole('button', { name: /^Sign in: / }).click()
  await expect(accountButton(page)).toBeVisible()

  await expect(main(page).getByRole('link').first()).toBeVisible()
  await shot(page, 'shot-overview-en')
  await vietnamese(page)
  await page.waitForLoadState('networkidle')
  await shot(page, 'shot-overview-vi')
  await english(page)

  await goTo(page, 'Orders')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-orders-en')

  await openCase(page, 'ORD-0008')
  await shot(page, 'shot-case-summary-en')
  await shot(page, 'shot-case-timeline-en', 'Timeline')
  await vietnamese(page)
  await page.waitForLoadState('networkidle')
  await shot(page, 'shot-case-summary-vi')
  await english(page)
  await tab(page, 'Evidence')
  await shot(page, 'shot-case-evidence-en')
  await tab(page, 'AI analysis')
  await expect(main(page).getByText('Rules only', { exact: true })).toBeVisible()
  await shot(page, 'shot-case-investigation-en')
  await tab(page, 'Proposal')
  await shot(page, 'shot-case-proposal-en')
  await tab(page, 'History')
  await shot(page, 'shot-case-history-en')

  await goTo(page, 'To do')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-work-en')
  await goTo(page, 'Receivables')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await tall(page, 1300)
  await shot(page, 'shot-watching-en')
  await tall(page)
  // The revenue of the period, then the orders behind its last line, which every amount opens.
  await goTo(page, 'Period revenue')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await tall(page, 1350)
  await shot(page, 'shot-period-revenue-en')
  await tall(page)
  await shot(page, 'shot-period-revenue-credits-en', 'Credits other than sales')
  await main(page).getByRole('row', { name: /^Sales revenue/ }).getByRole('button').last().click()
  await expect(page.getByRole('dialog').getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-period-revenue-orders-en')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await goTo(page, 'Proposals')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-proposals-en')

  // Channel analysis: three line tabs (Measures, Advice, Sharing with the bank). The advice is shown as built, with
  // its sections closed.
  await goTo(page, 'Channel analysis')
  await tab(page, 'Measures')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-channels-measures-en')
  await tab(page, 'Advice')
  await expect(main(page).getByRole('group', { name: 'Verdicts by channel' })).toBeVisible()
  await shot(page, 'shot-channels-advice-en')

  // The owner agrees to share the channel advice, so that the Sharing tab shows the status, who set it and when, and
  // the bank user has a business to open. One button per row; the dialog confirms.
  await tab(page, 'Sharing with the bank')
  await main(page).getByRole('button', { name: 'Agree to share: Payment channel advice', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Agree to share', exact: true }).click()
  await expect(dialog).toHaveCount(0)
  await expect(main(page).getByRole('button', { name: 'Withdraw: Payment channel advice', exact: true })).toBeVisible()
  await shot(page, 'shot-channels-sharing-en')
})

test('the credits not tied to an order, as Accountant MCH-C', async ({ page }) => {
  await signIn(page, 'Accountant MCH-C')
  await goTo(page, 'Untied credits')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'shot-credits-en')
})

test('the Settings dialog over the Overview, as Owner MCH-A', async ({ page }) => {
  await signIn(page, 'Owner MCH-A')
  await setLanguage(page, 'en')
  await goTo(page, 'Overview')
  await pressAccountItem(page, 'Settings')
  await expect(page.getByRole('dialog', { name: 'Settings' })).toBeVisible()
  await shot(page, 'shot-settings-en')
})

test('the bank screen, as Bank staff', async ({ page }) => {
  await signIn(page, 'Bank staff')
  const businesses = main(page).getByRole('list', { name: 'List of businesses' })
  await expect(businesses.getByRole('link').first()).toBeVisible()
  await shot(page, 'shot-businesses-en')
  await businesses.getByRole('link').first().click()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(main(page).getByRole('heading', { level: 2, name: 'Verdict for each channel' })).toBeVisible()
  await shot(page, 'shot-bank-en')
})

test('journey 1, money at risk: ORD-0043 as Accountant MCH-C', async ({ page }) => {
  await signIn(page, 'Accountant MCH-C')
  await goTo(page, 'To do')
  await expect(main(page).getByRole('row').nth(1)).toBeVisible()
  await shot(page, 'journey-1-overview')
  await openCase(page, 'ORD-0043')
  await tall(page, 1200)
  await shot(page, 'journey-1-summary')
  await tab(page, 'Proposal')
  await shot(page, 'journey-1-proposal')
  await approve(page)
  await expect(page.getByRole('button', { name: 'Export case file' })).toBeVisible()
  await shot(page, 'journey-1-approved')
  await page.getByRole('button', { name: 'Export case file' }).click()
  await expect(page.getByText(/Nothing .*sent/i).first()).toBeVisible()
  await shot(page, 'journey-1-exported')
  // The letter to the carrier, which can be printed or copied from the approval on: the letter alone.
  await main(page).getByRole('region', { name: 'Letter to J&T Express' }).screenshot({ path: resolve(IMAGES, 'journey-1-letter.png') })
  // The accountant sent it on their own and says so; the case then waits for its bank credit.
  await main(page).getByRole('button', { name: /^Confirm as sent/ }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm as sent', exact: true }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await shot(page, 'journey-1-sent')
})

test('journey 2, the customer\'s money: ORD-0008 by two different approvers (MCH-A)', async ({ page }) => {
  await signIn(page, 'Owner MCH-A')
  await openCase(page, 'ORD-0008')
  await tall(page, 1200)
  await shot(page, 'journey-2-summary')
  await tab(page, 'Proposal')
  await shot(page, 'journey-2-proposal')
  await approve(page)
  await expect(page.getByText('You have approved. A second approver is required.')).toBeVisible()
  await shot(page, 'journey-2-first-approval')
  await signOut(page)
  await tall(page)
  await signIn(page, 'Second approver MCH-A')
  await goTo(page, 'Proposals')
  await expect(main(page).getByRole('row').filter({ hasText: 'ORD-0008' }).first()).toBeVisible()
  await shot(page, 'journey-2-second-approver')
  await approveFromProposals(page, 'ORD-0008')
  await openApproved(page, 'ORD-0008')
  await tall(page, 1200)
  await expect(page.getByRole('button', { name: 'Export case file' })).toBeVisible()
  await shot(page, 'journey-2-approved')
})

test('journey 3, nothing to chase: ORD-0028 as Owner MCH-B', async ({ page }) => {
  await signIn(page, 'Owner MCH-B')
  await expect(main(page).getByRole('link').first()).toBeVisible()
  await shot(page, 'journey-3-overview')
  await goTo(page, 'Receivables')
  const waiting = main(page).getByRole('row').filter({ hasText: 'ORD-0028' }).first()
  await expect(waiting).toContainText('Not yet due')
  await tall(page, 1200)
  await shot(page, 'journey-3-watching', waiting)
  await expect(waiting).toBeInViewport()
  await tall(page)
  await main(page).getByRole('link', { name: 'ORD-0028', exact: true }).first().click()
  await expect(page.getByRole('heading', { level: 1, name: /ORD-0028/ })).toBeVisible()
  await shot(page, 'journey-3-case')
})

test('journey 4, books wrong, money right: ORD-0009 by two people (MCH-A)', async ({ page }) => {
  await signIn(page, 'Owner MCH-A')
  await openCase(page, 'ORD-0009')
  await tall(page, 1200)
  await shot(page, 'journey-4-summary')
  await tab(page, 'Proposal')
  await shot(page, 'journey-4-proposal', 'Books check')
  await approve(page)
  await signOut(page)
  await tall(page)
  await signIn(page, 'Second approver MCH-A')
  await approveFromProposals(page, 'ORD-0009')
  await goTo(page, 'Proposals')
  await tab(page, /^All/)
  await page.getByRole('combobox').selectOption('APPROVED')
  await expect(main(page).getByRole('row').filter({ hasText: 'ORD-0009' }).first()).toBeVisible()
  await shot(page, 'journey-4-approved')
})

test('the edge case: the pair ORD-0036 and ORD-0037 as Owner MCH-B, then Accountant MCH-B', async ({ page }) => {
  await signIn(page, 'Owner MCH-B')
  await openCase(page, 'ORD-0036')
  await expect(page.locator('input[value="ACCEPT_GATEWAY_LINK"]').first()).toBeAttached()
  await tall(page, 1200)
  await shot(page, 'journey-edge-pair', 'Two orders with conflicting links')
  await page.locator('input[value="ACCEPT_GATEWAY_LINK"]').check({ force: true })
  await main(page).getByRole('textbox').fill('The payment gateway reference was checked.')
  await page.getByRole('button', { name: /^Record the decision/ }).click()
  await expect(page.getByRole('button', { name: 'Approve', exact: true })).toBeVisible()
  await shot(page, 'journey-edge-decided', 'Two orders with conflicting links')
  await approve(page)
  await signOut(page)
  await tall(page)
  await signIn(page, 'Accountant MCH-B')
  await approveFromProposals(page, 'ORD-0036')
  await openApproved(page, 'ORD-0036')
  await tall(page, 1200)
  await page.getByRole('button', { name: 'Export case file' }).click()
  await expect(page.getByText(/Nothing .*sent/i).first()).toBeVisible()
  await shot(page, 'journey-edge-exported')
})
