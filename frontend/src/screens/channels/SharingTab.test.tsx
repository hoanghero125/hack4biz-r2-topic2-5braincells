// Sharing with the bank: one card per purpose, with its status as a chip, and the button in the same card.
import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, dict, makeConsent, openApp } from '../../acceptance/test/contractApi'
import { BASE, OWNER_ID, buildCaseWorld } from '../../acceptance/test/caseWorld'

const s = dict.vi.channels.sharing

async function open() {
  const world = buildCaseWorld()
  world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED', { userId: OWNER_ID })]
  await openApp({ path: `${BASE}/channels?tab=sharing`, signedInAs: OWNER_ID, world })
  const list = await screen.findByRole('list', { name: s.tableLabel }, { timeout: 10_000 })
  return within(list).getAllByRole('listitem')
}

describe('Sharing with the bank', () => {
  it('is one card per purpose, not a table', async () => {
    const cards = await open()
    expect(screen.queryByRole('table')).toBeNull()
    expect(cards).toHaveLength(2)
    expect(cards[0]!.textContent).toContain(s.purposes.BANK_ADVISORY.name)
    expect(cards[1]!.textContent).toContain(s.purposes.FINANCING_PRECHECK.name)
  })

  it('shows the status as a chip and the button inside the same card', async () => {
    const [granted, notAsked] = await open()
    expect(within(granted!).getByText(s.status.GRANTED).closest('[data-tone]')).not.toBeNull()
    expect(within(granted!).getByRole('button', { name: new RegExp(`^${s.withdraw}`) })).toBeVisible()
    expect(within(notAsked!).getByText(s.status.NOT_ASKED).closest('[data-tone]')).not.toBeNull()
    expect(within(notAsked!).getByRole('button', { name: new RegExp(`^${s.grant}`) })).toBeVisible()
  })

  it('says who set it and when only after a decision', async () => {
    const [granted, notAsked] = await open()
    expect(granted!.textContent).toContain('05/12/2026')
    expect(notAsked!.textContent).not.toContain(dict.vi.common.emptyValue)
    expect(notAsked!.textContent).not.toMatch(/\d{2}\/\d{2}\/\d{4}/)
  })
})
