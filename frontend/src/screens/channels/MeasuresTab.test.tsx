import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fixtureMeasures } from '../../api/fixtures/overviewData'
import { ACCOUNTANT, M1, dict, interpolate, setup, vnd } from '../../acceptance/harness'

async function openMeasures(language: 'vi' | 'en') {
  await setup({ path: `/merchants/${M1}/channels?tab=measures`, signedInAs: ACCOUNTANT, language })
  const region = await screen.findByRole('region', { name: dict[language].channels.measures.tableLabel.CHANNEL }, { timeout: 10_000 })
  const table = within(region).getByRole('table')
  await waitFor(() => expect(within(table).getAllByRole('row').length).toBeGreaterThan(1))
  return table
}

for (const language of ['vi', 'en'] as const) {
  describe(`Measures table (${language})`, () => {
    const c = dict[language].channels.measures.columns

    it('puts the owed and held money right after the name', async () => {
      const table = await openMeasures(language)
      const heads = within(table).getAllByRole('columnheader').map((h) => h.textContent?.trim())
      expect(heads[1]).toBe(c.owed)
      expect(heads[2]).toBe(c.held)
    })

    it('keeps one header for orders and shows the number of orders due in the same cell', async () => {
      const table = await openMeasures(language)
      const heads = within(table).getAllByRole('columnheader').map((h) => h.textContent?.trim())
      expect(heads).not.toContain(language === 'vi' ? 'Đơn đến hạn' : 'Orders due')
      expect(heads.length).toBeGreaterThanOrEqual(11)
      const index = heads.indexOf(c.orders)
      const row = within(table).getAllByRole('row')[1]!
      const cell = within(row).getAllByRole('cell')[index]!
      expect(cell.textContent).toMatch(/\d+\D+\d+/)
    })
    it('leads from a row to its orders, and from an amount owed or held to those orders', async () => {
      const table = await openMeasures(language)
      const sheet = fixtureMeasures(M1, 'CHANNEL')
      const row = sheet.rows.find((r) => r.openOwed.totalVnd !== 0)!
      const name = within(table).getByRole('link', { name: row.key })
      expect(name.getAttribute('href')).toBe(`/merchants/${M1}/orders?channel=${encodeURIComponent(row.key)}`)
      const says = (key: string) => interpolate(dict[language].channels.measures.seeOrders, { figure: c.owed, row: key })
      const owed = within(table).getAllByRole('link').find((l) => l.textContent?.includes(says(row.key)))!
      expect(owed.getAttribute('href')).toBe(`/merchants/${M1}/orders?channel=${encodeURIComponent(row.key)}&status=LOSS&isException=true`)
      // A match rate leads to the due orders it is counted over.
      const full = within(table).getAllByRole('link').find((l) => l.textContent?.includes(interpolate(dict[language].channels.measures.seeOrders, { figure: c.full, row: row.key })))!
      expect(full.textContent).toContain(`${row.fullyMatched.numerator}/${row.dueOrders}`)
      expect(full.getAttribute('href')).toBe(`/merchants/${M1}/orders?channel=${encodeURIComponent(row.key)}&status=DUE`)
      // A zero is not a link.
      const zero = sheet.rows.find((r) => r.openOwed.totalVnd === 0)!
      expect(within(table).getAllByRole('link').filter((l) => l.textContent?.includes(says(zero.key)))).toEqual([])
    })

    it('shows the age of the open amounts of the whole business, then of the channel picked', async () => {
      await openMeasures(language)
      const m = dict[language].channels.measures
      const sheet = fixtureMeasures(M1, 'CHANNEL')
      const aged = (row: string) => within(screen.getByRole('region', { name: interpolate(m.ageing.tableLabel, { row }) })).getByRole('table')
      const amounts = (table: HTMLElement) => within(table).getAllByRole('row').slice(1).map((r) => within(r).getAllByRole('cell').slice(1).map((d) => d.textContent?.trim()))
      const wanted = (row: (typeof sheet)['total']) => [
        ...row.ageing.map((b) => [`${vnd(b.owedVnd)} ₫`, `${vnd(b.heldVnd)} ₫`]),
        // the total rests on an assumed card rail, so it carries the label the table above gives it
        [`${vnd(row.openOwed.totalVnd)} ₫${row.openOwed.assumedCardRailVnd ? ` ${dict[language].orders.labels.ASSUMED_CARD_RAIL.label}` : ''}`, `${vnd(row.openHeld.totalVnd)} ₫`],
      ]
      expect(amounts(aged(m.total))).toEqual(wanted(sheet.total))
      const row = sheet.rows.find((r) => r.openOwed.totalVnd !== 0)!
      await userEvent.selectOptions(screen.getByRole('combobox', { name: m.group.CHANNEL }), row.key)
      expect(amounts(aged(row.key))).toEqual(wanted(row))
    })

    it('counts the unresolved exceptions of each channel by kind, each count leading to its orders', async () => {
      await openMeasures(language)
      const m = dict[language].channels.measures
      const sheet = fixtureMeasures(M1, 'CHANNEL')
      const region = screen.getByRole('region', { name: m.ageing.unresolvedLabel.CHANNEL })
      const lines = within(within(region).getByRole('table')).getAllByRole('row').slice(1)
      expect(lines).toHaveLength(sheet.rows.length + 1)
      const kinds = ['LOSS', 'EXCESS', 'BOOKKEEPING'] as const
      for (const [i, row] of [...sheet.rows, sheet.total].entries()) {
        const cells = within(lines[i]!).getAllByRole('cell')
        for (const [k, kind] of kinds.entries()) {
          const count = row.unresolved.find((u) => u.differenceType === kind)!.count
          expect(cells[k + 1]!.textContent?.trim()).toMatch(new RegExp(`^${count}(\\D|$)`))
          const link = within(cells[k + 1]!).queryByRole('link')
          const channel = row === sheet.total ? '' : `channel=${encodeURIComponent(row.key)}&`
          expect(link?.getAttribute('href') ?? null).toBe(count === 0 ? null : `/merchants/${M1}/orders?${channel}status=${kind}&isException=true`)
        }
      }
    })
  })
}
