import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ACCOUNTANT, M1, dict, setup } from '../../acceptance/harness'

async function openMeasures(language: 'vi' | 'en') {
  await setup({ path: `/merchants/${M1}/channels?tab=measures`, signedInAs: ACCOUNTANT, language })
  const table = await screen.findByRole('table', {}, { timeout: 5000 })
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
  })
}
