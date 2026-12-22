// The period revenue screen read as an accountant reads it: one column per channel and one for all channels, the
// lines from money received to revenue, the credits that are not sales, and the way from a line to its orders.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { fixturePeriodRevenue } from '../../api/fixtures/periodData'
import { ACCOUNTANT, M1, dict, setup, vnd } from '../../acceptance/harness'
import { installDialogPolyfill } from '../../acceptance/test/ui'

beforeAll(installDialogPolyfill)

const PATH = `/merchants/${M1}/period-revenue`

async function openBridge(language: 'vi' | 'en' = 'vi') {
  const app = await setup({ path: PATH, signedInAs: ACCOUNTANT, language })
  const region = await screen.findByRole('region', { name: dict[language].period.bridge.tableLabel }, { timeout: 10_000 })
  return { app, table: within(region).getByRole('table') }
}

const rowNamed = (table: HTMLElement, name: string) => {
  const row = within(table).getAllByRole('row').find((r) => within(r).queryAllByRole('rowheader')[0]?.textContent?.includes(name))
  expect(row, `a row named ${name}`).toBeDefined()
  return row!
}

for (const language of ['vi', 'en'] as const) {
  const p = dict[language].period
  describe(`Period revenue (${language})`, () => {
    it('is reached from the side bar', async () => {
      await setup({ path: `/merchants/${M1}/overview`, signedInAs: ACCOUNTANT, language })
      const nav = await screen.findByRole('navigation', { name: dict[language].shell.navigationLabel })
      const link = within(nav).getByRole('link', { name: dict[language].shell.nav.period })
      expect(link.getAttribute('href')).toBe(PATH)
    })

    it('has one column per channel, then all channels, and says it is not a tax return', async () => {
      const { table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const heads = within(table).getAllByRole('columnheader').map((h) => h.textContent ?? '')
      expect(heads).toHaveLength(data.channels.length + 2)
      data.channels.forEach((c, i) => expect(heads[i + 1]).toContain(c.key))
      expect(heads.at(-1)).toContain(p.bridge.total)
      expect(screen.getByText(p.reviewNote)).toBeTruthy()
    })

    it('ends every column at its gross revenue', async () => {
      const { table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const cells = within(rowNamed(table, p.bridge.gross)).getAllByRole('cell')
      const columns = [...data.channels, data.total]
      expect(cells).toHaveLength(columns.length)
      columns.forEach((c, i) => expect(cells[i]!.textContent).toContain(vnd(c.grossRevenueVnd)))
    })

    it('names the platform deduction a contract deduction, never a tax', async () => {
      const { table } = await openBridge(language)
      expect(rowNamed(table, p.bridge.lines.CONTRACT_DEDUCTION.label)).toBeTruthy()
      const names = within(table).getAllByRole('rowheader').map((h) => h.textContent ?? '')
      expect(names.join(' ')).not.toMatch(language === 'vi' ? /thuế/i : /\btax\b/i)
    })

    it('keeps the assumed card rail label on the payment fee it rests on', async () => {
      const { table } = await openBridge(language)
      const row = rowNamed(table, p.bridge.lines.PAYMENT_FEE.label)
      expect(row.textContent).toContain(dict[language].orders.labels.ASSUMED_CARD_RAIL.label)
    })

    it('links a channel to its orders', async () => {
      const { table } = await openBridge(language)
      const channel = fixturePeriodRevenue(M1).channels[0]!.key
      expect(within(table).getByRole('link', { name: channel }).getAttribute('href')).toBe(`/merchants/${M1}/orders?channel=${encodeURIComponent(channel)}`)
    })

    it('opens from any amount the orders behind it, which add up to the amount', async () => {
      const { app, table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const columns = [...data.channels, data.total]
      for (const name of [p.bridge.lines.PAYMENT_FEE.label, p.bridge.lines.OPEN_OWED.label, p.bridge.gross]) {
        const cells = within(rowNamed(table, name)).getAllByRole('cell')
        for (const [i, column] of columns.entries()) {
          const line = Object.entries(p.bridge.lines).find(([, l]) => l.label === name)?.[0]
          const amount = line ? column.lines.find((l) => l.line === line)!.amountVnd : column.grossRevenueVnd
          const button = within(cells[i]!).queryByRole('button', { name: new RegExp(vnd(amount).replace(/[.\s]/g, '.')) })
          // An amount of zero has no orders to show.
          if (amount === 0) {
            expect(button).toBeNull()
            continue
          }
          await app.user.click(button!)
          const dialog = await screen.findByRole('dialog')
          const rows = within(dialog).getAllByRole('row').slice(1)
          const behind = data.orders.filter((o) => column.key === 'ALL' || o.channel === column.key).filter((o) => (line ? o.lines.some((l) => l.line === line) : o.grossRevenueVnd !== 0))
          expect(rows).toHaveLength(behind.length + 1)
          behind.forEach((o, n) => expect(within(rows[n]!).getByRole('link', { name: o.orderId }).getAttribute('href')).toBe(`/merchants/${M1}/orders/${o.orderId}`))
          expect(rows.at(-1)!.textContent).toContain(vnd(amount))
          await app.user.click(within(dialog).getByRole('button', { name: p.behind.close }))
          await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
        }
      }
    })

    it('leads from an open line to the same orders in the Orders list', async () => {
      const { app, table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const owing = data.channels.findIndex((c) => c.lines.some((l) => l.line === 'OPEN_OWED' && l.amountVnd !== 0))
      await app.user.click(within(within(rowNamed(table, p.bridge.lines.OPEN_OWED.label)).getAllByRole('cell')[owing]!).getByRole('button'))
      const link = within(await screen.findByRole('dialog')).getByRole('link', { name: p.behind.inOrders })
      expect(link.getAttribute('href')).toBe(`/merchants/${M1}/orders?channel=${encodeURIComponent(data.channels[owing]!.key)}&status=LOSS`)
    })

    it('lists the credits that are not sales, flags the one of unknown origin, and ties them to the statement', async () => {
      await openBridge(language)
      const data = fixturePeriodRevenue(M1).bankCredits
      const table = within(screen.getByRole('region', { name: p.credits.tableLabel })).getByRole('table')
      const rows = within(table).getAllByRole('row').slice(1)
      expect(rows).toHaveLength(data.items.length)
      const unknown = rows.find((r) => r.textContent?.includes(p.credits.kinds.UNKNOWN_ORIGIN))!
      expect(within(unknown).getByText(p.credits.toCheck)).toBeTruthy()
      const summary = screen.getByRole('list', { name: p.credits.summaryLabel })
      expect(summary.textContent).toContain(vnd(data.totalCreditsVnd))
      expect(summary.textContent).toContain(vnd(data.nonSalesCreditsVnd))
      expect(summary.textContent).toContain(vnd(data.salesCreditsVnd))
    })

    it('reconciles the sales credits on the statement to the sales money received of the first line', async () => {
      const { table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const bank = data.bankCredits
      const summary = screen.getByRole('list', { name: p.credits.summaryLabel })
      const items = within(summary).getAllByRole('listitem').map((li) => li.textContent ?? '')
      // Every line that is not zero is named with its amount; a zero line is left out.
      for (const r of bank.reconciling) {
        const named = items.some((text) => text.includes(p.credits.reconciling[r.line]))
        expect(named, r.line).toBe(r.amountVnd !== 0)
      }
      const last = items.at(-1)!
      expect(last).toContain(p.credits.received)
      expect(last).toContain(vnd(bank.salesReceivedVnd))
      // The same figure opens the reconciliation table above.
      const first = within(table).getAllByRole('row').find((r) => r.textContent?.includes(p.bridge.lines.SALES_RECEIVED.label))!
      expect(within(first).getAllByRole('cell').at(-1)!.textContent).toContain(vnd(bank.salesReceivedVnd))
      expect(screen.getByText(p.credits.reconcilingNote)).toBeTruthy()
    })

    it('gives the table as a file whose columns, amounts and labels are those on the screen', async () => {
      const { table } = await openBridge(language)
      const data = fixturePeriodRevenue(M1)
      const link = screen.getByRole('link', { name: p.sheet.download })
      expect(link.getAttribute('download')).toBe(`REVIA-${p.sheet.file}-${M1}.csv`)
      const [kind, content] = link.getAttribute('href')!.split(',') as [string, string]
      expect(kind).toBe('data:text/csv;charset=utf-16le;base64')
      const text = new TextDecoder('utf-16le', { ignoreBOM: true }).decode(Uint8Array.from(atob(content), (c) => c.charCodeAt(0)))
      expect(text.charCodeAt(0)).toBe(0xfeff)
      const rows = text.slice(1).split('\r\n').map((line) => line.split('\t'))
      const rowOf = (name: string) => rows.find((r) => r[0] === name)!
      const columns = [...data.channels, data.total]
      expect(rowOf(p.bridge.item)).toHaveLength(columns.length + 2)
      // The same lines as on the screen, each a whole number, and every column still ends at its revenue.
      const onScreen = Object.values(p.bridge.lines).filter((l) => within(table).queryAllByRole('rowheader').some((h) => h.textContent?.includes(l.label)))
      const lines = onScreen.map((l) => rowOf(l.label))
      expect(lines.every((r) => r !== undefined)).toBe(true)
      columns.forEach((c, i) => {
        expect(lines.reduce((sum, r) => sum + Number(r[i + 1]), 0)).toBe(c.grossRevenueVnd)
        expect(Number(rowOf(p.bridge.gross)[i + 1])).toBe(c.grossRevenueVnd)
      })
      // An amount that rests on an assumption keeps its label.
      expect(rowOf(p.bridge.lines.PAYMENT_FEE.label).at(-1)).toContain(dict[language].orders.labels.ASSUMED_CARD_RAIL.label)
      expect(text).toContain(p.reviewNote)
      // Then every order with its share of each line: down the orders, a line adds up to its amount for all channels.
      const heads = rows.find((r) => r[0] === p.behind.columns.order)!
      const orders = data.orders.map((o) => rowOf(o.orderId))
      for (const l of onScreen) {
        const at = heads.indexOf(l.label)
        expect(orders.reduce((sum, r) => sum + Number(r[at]), 0)).toBe(Number(rowOf(l.label).at(-2)))
      }
      for (const item of data.bankCredits.items) expect(rowOf(item.statementLineId).at(-1)).toBe(String(item.amountVnd))
    })

    it('makes a credit to verify stand out from the classified ones', async () => {
      await openBridge(language)
      const table = within(screen.getByRole('region', { name: p.credits.tableLabel })).getByRole('table')
      const toCheck = within(table).getByText(p.credits.toCheck).closest('[data-tone]')!
      const classified = within(table).getAllByText(p.credits.classified)[0]!.closest('[data-tone]')!
      expect(toCheck.getAttribute('data-tone')).toBe('action')
      expect(classified.getAttribute('data-tone')).toBe('neutral')
      expect(toCheck.querySelector('span[aria-hidden="true"]')).not.toBeNull()
    })
  })
}

describe('Period revenue states', () => {
  it('says so when the reconciliation cannot be read, and offers to try again', async () => {
    await setup({
      path: PATH,
      signedInAs: ACCOUNTANT,
      intercept: (call) => (call.path.endsWith('/period-revenue') ? new Response(JSON.stringify({ code: 'INTERNAL', message: 'x' }), { status: 500, headers: { 'Content-Type': 'application/json' } }) : undefined),
    })
    await waitFor(() => expect(screen.getByText(dict.vi.period.bridge.error)).toBeTruthy(), { timeout: 10_000 })
    expect(screen.getByRole('button', { name: dict.vi.common.retry })).toBeTruthy()
  })
})
