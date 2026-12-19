// UI AC-2 to AC-5, AC-7 and AC-8 of the shell restyle (S1), in the jsdom part. Browser-only checks are in e2e/ui.spec.ts.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  TRADE_NAME_A,
  bodyRows,
  cellAt,
  dict,
  headers,
  idsOf,
  makeWorld,
  openApp,
  ordersTable,
  rowOf,
  switchTo,
  type App,
  type World,
} from './test/contractApi'
import { EN, VI, confirmSignOut, installDialogPolyfill, norm, statusTexts, textOf, navigation, waitForPageText } from './test/ui'
import { pressAccountItem, queryAccountButton } from './test/accountMenu'

beforeAll(installDialogPolyfill)

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const OVERVIEW = `/merchants/${MERCHANT_A}/overview`
const t = dict.vi
const OWNER_NAME = 'Test Owner One'

async function open(path: string, options: { world?: World; language?: 'vi' | 'en' } = {}): Promise<App> {
  return openApp({ path, signedInAs: OWNER, ...options })
}
const h1s = () => screen.queryAllByRole('heading', { level: 1 })
async function overviewReady() {
  return screen.findByRole('heading', { level: 1, name: VI.overviewTitle })
}

describe('UI AC-2 sidebar', () => {
  it('UI AC-2 the sidebar shows the REVIA logo, one image named REVIA', async () => {
    await open(OVERVIEW)
    await overviewReady()
    const nav = navigation()
    expect(within(nav).getByRole('img', { name: 'REVIA' })).toBeInTheDocument()
  })

  it('UI AC-2 the entries are Tổng quan and Đơn hàng, in this order, and the old six groups are gone', async () => {
    await open(OVERVIEW)
    await overviewReady()
    const nav = navigation()
    const overview = within(nav).getByRole('link', { name: new RegExp(`^${VI.navOverview}`) })
    const orders = within(nav).getByRole('link', { name: new RegExp(`^${VI.navOrders}`) })
    expect(overview.compareDocumentPosition(orders) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    for (const gone of ['Nạp dữ liệu', 'Dự báo và đơn hàng', 'Đối chiếu', 'Điều tra nguyên nhân']) {
      expect(within(nav).queryByText(gone), gone).not.toBeInTheDocument()
    }
  })

  it('UI AC-2 the entries are links to the Overview and to the Orders of the merchant', async () => {
    await open(OVERVIEW)
    await overviewReady()
    const nav = navigation()
    expect(within(nav).getByRole('link', { name: new RegExp(`^${VI.navOverview}`) })).toHaveAttribute('href', OVERVIEW)
    expect(within(nav).getByRole('link', { name: new RegExp(`^${VI.navOrders}`) })).toHaveAttribute('href', ORDERS)
  })

  it('UI AC-2 no entry leads to the not-available page', async () => {
    const app = await open(OVERVIEW)
    await overviewReady()
    const names = within(navigation())
      .getAllByRole('link')
      .map((a) => a.getAttribute('href') as string)
    expect(names.length).toBeGreaterThanOrEqual(2)
    for (const href of names) {
      await app.go(href)
      await waitFor(() => expect(h1s().length).toBe(1))
      expect(screen.queryByRole('heading', { name: t.notAvailable.title }), href).not.toBeInTheDocument()
    }
  })

  it('UI AC-2 the entry of the open screen has aria-current="page", the others have not', async () => {
    const app = await open(OVERVIEW)
    await overviewReady()
    const current = () =>
      within(navigation())
        .getAllByRole('link')
        .filter((a) => a.getAttribute('aria-current') === 'page')
        .map((a) => a.getAttribute('href'))
    expect(current()).toEqual([OVERVIEW])
    await app.go(ORDERS)
    await ordersTable()
    expect(current()).toEqual([ORDERS])
  })

  it('UI AC-2 on a case the current entry is Đơn hàng', async () => {
    await open(`${ORDERS}/T-ORD-0001`)
    await waitFor(() => expect(within(navigation()).getByRole('link', { name: new RegExp(`^${VI.navOrders}`) })).toHaveAttribute('aria-current', 'page'))
  })

  it('UI AC-2 the bottom of the sidebar shows the trade name, the user\'s name and the role', async () => {
    await open(OVERVIEW)
    await overviewReady()
    const nav = textOf(navigation())
    expect(nav).toContain(TRADE_NAME_A)
    expect(nav).toContain(OWNER_NAME)
    expect(nav).toContain(t.common.roles.MERCHANT_OWNER)
  })

  it('UI AC-2 the account button in the sidebar is the only one; its menu holds "Đăng xuất", which signs out', async () => {
    const app = await open(OVERVIEW)
    await overviewReady()
    expect(document.querySelectorAll('[data-nav-foot] button[aria-haspopup="menu"]')).toHaveLength(1)
    await pressAccountItem(app.user, VI.signOut, navigation())
    await confirmSignOut(app.user)
    await waitFor(() => expect(app.callsTo('DELETE', '/api/session')).toHaveLength(1))
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
    expect(await screen.findByRole('heading', { name: t.signIn.title })).toBeInTheDocument()
  })

  it('UI AC-2 in English the entries read Overview and Orders', async () => {
    const app = await open(OVERVIEW)
    await overviewReady()
    await switchTo(app, 'en')
    const nav = await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })
    expect(within(nav).getByRole('link', { name: new RegExp(`^${EN.navOverview}`) })).toBeInTheDocument()
    expect(within(nav).getByRole('link', { name: new RegExp(`^${EN.navOrders}`) })).toBeInTheDocument()
    expect(within(nav).queryByText(VI.navOverview)).not.toBeInTheDocument()
    expect(within(nav).queryByText(VI.navOrders)).not.toBeInTheDocument()
  })
})

describe('UI AC-3 header', () => {
  for (const [name, path] of [
    ['Overview', OVERVIEW],
    ['Orders', ORDERS],
    ['a screen that does not exist yet', `/merchants/${MERCHANT_A}/channels`],
  ] as const) {
    it(`UI AC-3 ${name} has exactly one h1`, async () => {
      await open(path)
      if (path === OVERVIEW) await overviewReady()
      await waitFor(() => expect(h1s()).toHaveLength(1))
    })
  }

  for (const [name, path] of [
    ['Overview', OVERVIEW],
    ['Orders', ORDERS],
  ] as const) {
    it(`UI AC-3 ${name}: under the h1 the context line reads "{tradeName} · Dữ liệu đến dd/MM/yyyy" from meta.cutoffDate`, async () => {
      await open(path)
      await waitForPageText(`${TRADE_NAME_A} · Dữ liệu đến 10/12/2026`)
    })

    it(`UI AC-3 ${name}: the cut-off date appears once on the screen`, async () => {
      await open(path)
      await waitForPageText(`${TRADE_NAME_A} · Dữ liệu đến 10/12/2026`)
      if (path === ORDERS) await ordersTable()
      else await overviewReady()
      const count = norm(document.body.textContent).split('10/12/2026').length - 1
      expect(count).toBe(1)
    })
  }

  it('UI AC-3 the cut-off date follows meta.cutoffDate', async () => {
    await open(ORDERS, { world: makeWorld({}, { cutoffDate: '2026-11-03' }) })
    await waitForPageText(`${TRADE_NAME_A} · Dữ liệu đến 03/11/2026`)
  })

  it('UI AC-3 an invalid cut-off date prints the dash, never "undefined" or "NaN"', async () => {
    await open(ORDERS, { world: makeWorld({}, { cutoffDate: 'garbage' }) })
    await ordersTable()
    await waitForPageText(`${TRADE_NAME_A} · Dữ liệu đến ${t.common.emptyValue}`)
    expect(document.body.textContent).not.toMatch(/undefined|NaN|garbage/)
  })

  it('UI AC-3 the status pill always says the assistant only proposes and a named approver acts', async () => {
    await open(ORDERS, { world: makeWorld({}, { aiAvailable: true, dataSource: 'ENGINE' }) })
    await ordersTable()
    expect(statusTexts()).toContain(VI.principle)
  })

  it('UI AC-3 when aiAvailable is false a second pill says AI is off and the figures come from the rules', async () => {
    await open(ORDERS, { world: makeWorld({}, { aiAvailable: false, dataSource: 'ENGINE' }) })
    await ordersTable()
    expect(statusTexts()).toContain(VI.principle)
    expect(statusTexts()).toContain(VI.aiOff)
  })

  it('UI AC-3 when aiAvailable is true there is no "AI is off" pill', async () => {
    await open(ORDERS, { world: makeWorld({}, { aiAvailable: true, dataSource: 'ENGINE' }) })
    await ordersTable()
    expect(statusTexts()).toContain(VI.principle)
    expect(statusTexts()).not.toContain(VI.aiOff)
  })

  it('UI AC-3 when dataSource is SAMPLE a pill says the data is sample data and actions are not stored', async () => {
    await open(ORDERS, { world: makeWorld({}, { dataSource: 'SAMPLE' }) })
    await ordersTable()
    expect(statusTexts()).toContain(VI.sample)
  })

  it('UI AC-3 when dataSource is ENGINE there is no sample pill, and the old banner sentences are gone', async () => {
    await open(ORDERS, { world: makeWorld({}, { dataSource: 'ENGINE', dataChecksum: 'abc', commit: 'def' }) })
    await ordersTable()
    expect(statusTexts()).not.toContain(VI.sample)
    expect(document.body.textContent).not.toContain('Đang hiển thị dữ liệu mẫu')
    expect(document.body.textContent).not.toContain('Trợ lý AI chưa sẵn sàng')
  })

  it('UI AC-3 the sign-in page shows the sample pill too', async () => {
    await openApp({ path: '/sign-in', world: makeWorld({}, { dataSource: 'SAMPLE' }) })
    await screen.findByRole('heading', { name: t.signIn.title })
    await waitFor(() => expect(statusTexts()).toContain(VI.sample))
  })

  it('UI AC-3 the pills are not repeated by the screen under them', async () => {
    await open(ORDERS, { world: makeWorld({}, { dataSource: 'SAMPLE' }) })
    await ordersTable()
    expect(statusTexts().filter((s) => s === VI.sample)).toHaveLength(1)
    expect(statusTexts().filter((s) => s === VI.principle)).toHaveLength(1)
  })

  for (const [name, path] of [
    ['Overview', OVERVIEW],
    ['Orders', ORDERS],
  ] as const) {
    // Changed: the header no longer holds a language switch; the gear opens Settings, where the language is chosen.
    it(`UI AC-3 ${name} has the account menu for Settings and no language switch in the header`, async () => {
      await open(path)
      if (path === OVERVIEW) await overviewReady()
      await waitFor(() => expect(h1s()).toHaveLength(1))
      expect(screen.queryAllByRole('button', { name: t.common.language.switchToEn })).toHaveLength(0)
      expect(queryAccountButton()).not.toBeNull()
    })
  }
})

describe('UI AC-4 orders: the code is a link, a separate control opens the panel', () => {
  it('UI AC-4 the order code is a link to /merchants/{id}/orders/{orderId}', async () => {
    await open(ORDERS)
    const table = await ordersTable()
    const [first] = idsOf(bodyRows(table))
    const row = rowOf(table, first!)
    const link = within(row).getByRole('link', { name: new RegExp(first!) })
    expect(link).toHaveAttribute('href', `${ORDERS}/${first}`)
  })

  it('UI AC-4 following the link goes to the case address', async () => {
    const app = await open(ORDERS)
    const table = await ordersTable()
    const [first] = idsOf(bodyRows(table))
    await app.user.click(within(rowOf(table, first!)).getByRole('link', { name: new RegExp(first!) }))
    await waitFor(() => expect(app.pathname()).toBe(`${ORDERS}/${first}`))
  })

  it('UI AC-4 a separate named control opens the detail panel and does not leave Orders', async () => {
    const app = await open(ORDERS)
    const table = await ordersTable()
    const second = idsOf(bodyRows(table))[1]!
    const name = t.orders.table.openDetail.replace('{orderId}', second)
    const button = within(rowOf(table, second)).getByRole('button', { name })
    expect(within(rowOf(table, second)).queryAllByRole('link').every((a) => a !== button)).toBe(true)
    await app.user.click(button)
    expect(await screen.findAllByText(t.orders.detail.feeBreakdown, { exact: false })).not.toHaveLength(0)
    expect(app.pathname()).toBe(ORDERS)
  })
})

const MONEY_AT_END = /^\d{1,3}(\.\d{3})* ₫$/

describe('UI AC-5 amounts', () => {
  it('UI AC-5 every amount cell of the Orders table reads d.ddd ₫', async () => {
    await open(ORDERS)
    const table = await ordersTable()
    const money = headers(table).filter((th) => /VND|₫|thực nhận|chênh lệch/i.test(textOf(th)) && !/ngày/i.test(textOf(th)))
    expect(money.length, 'an amount column').toBeGreaterThan(0)
    const id = idsOf(bodyRows(table))[0] as string
    for (const th of money) expect(norm(cellAt(table, id, th)), textOf(th)).toMatch(MONEY_AT_END)
  })

  it('UI AC-5 no figure next to a ₫ sign is written any other way, on Orders', async () => {
    await open(ORDERS)
    await ordersTable()
    const written = [...norm(document.body.textContent).matchAll(/(-?[\d.,]+) ?₫/g)].map((m) => m[1] as string)
    expect(written.length).toBeGreaterThan(0)
    for (const figure of written) expect(figure).toMatch(/^\d{1,3}(\.\d{3})*$/)
  })
})

describe('UI AC-7 every repeated control names its order', () => {
  it('UI AC-7 in Orders every link and button of a row has its order code in its accessible name', async () => {
    await open(ORDERS)
    const table = await ordersTable()
    for (const row of bodyRows(table).slice(0, 10)) {
      const code = /T-ORD-\d{4}/.exec(row.textContent ?? '')![0]
      const controls = [...within(row).queryAllByRole('link'), ...within(row).queryAllByRole('button')]
      expect(controls.length, code).toBeGreaterThan(0)
      for (const control of controls) {
        const name = control.getAttribute('aria-label') ?? control.textContent ?? ''
        expect(name, `${code}: ${control.tagName}`).toContain(code)
      }
    }
  })
})

describe('UI AC-8 two languages', () => {
  it('UI AC-8 after the switch the shell and Orders show none of the Vietnamese strings of the new header', async () => {
    const app = await open(ORDERS)
    await ordersTable()
    await switchTo(app, 'en')
    await screen.findByRole('heading', { name: dict.en.orders.title })
    expect(within(navigation('en')).getByRole('link', { name: new RegExp(`^${EN.navOverview}`) })).toBeInTheDocument()
    const text = norm(document.body.textContent)
    for (const vi of [VI.principle, VI.aiOff, VI.sample, 'Dữ liệu đến', VI.signOut, VI.navOverview]) {
      expect(text, vi).not.toContain(vi)
    }
    expect(h1s()).toHaveLength(1)
  })

  it('UI AC-8 the pills read in English after the switch, never Vietnamese', async () => {
    const app = await open(ORDERS, { world: makeWorld({}, { dataSource: 'SAMPLE', aiAvailable: false }) })
    await ordersTable()
    await switchTo(app, 'en')
    await screen.findByRole('heading', { name: dict.en.orders.title })
    const pills = statusTexts()
    expect(pills.length).toBeGreaterThanOrEqual(3)
    for (const pill of pills) expect(pill).not.toMatch(/[ăâđêôơưàáạảãèéẹẻẽìíịỉĩòóọỏõùúụủũỳýỵỷỹ]/i)
  })
})
