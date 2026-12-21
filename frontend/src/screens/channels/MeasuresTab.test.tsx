import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fixtureMeasures } from '../../api/fixtures/overviewData'
import { ACCOUNTANT, M1, dict, interpolate, setup, vnd } from '../../acceptance/harness'

async function openMeasures(language: 'vi' | 'en') {
  await setup({ path: `/merchants/${M1}/channels?tab=measures`, signedInAs: ACCOUNTANT, language })
  const region = await screen.findByRole('region', { name: dict[language].channels.measures.tableLabel.CHANNEL }, { timeout: 5000 })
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
      // A zero is not a link.
      const zero = sheet.rows.find((r) => r.openOwed.totalVnd === 0)!
      expect(within(table).getAllByRole('link').filter((l) => l.textContent?.includes(says(zero.key)))).toEqual([])
    })

    it('shows the age of the open amounts and the unresolved orders of the whole business', async () => {
      await openMeasures(language)
      const a = dict[language].channels.measures.ageing
      const total = fixtureMeasures(M1, 'CHANNEL').total
      const region = screen.getByRole('region', { name: a.tableLabel })
      const rows = within(within(region).getByRole('table')).getAllByRole('row').slice(1)
      expect(rows).toHaveLength(total.ageing.length + 1)
      expect(region.textContent).toContain(vnd(total.openOwed.totalVnd))
      const counts = screen.getByRole('list', { name: a.unresolvedLabel })
      const loss = total.unresolved.find((u) => u.differenceType === 'LOSS')!
      const link = within(counts).getByRole('link', { name: new RegExp(dict[language].common.kinds.LOSS) })
      expect(link.textContent).toContain(String(loss.count))
      expect(link.getAttribute('href')).toBe(`/merchants/${M1}/orders?status=LOSS&isException=true`)
    })
  })
}
