// API AC-3: the detail panel shows the name of an order's cause, read from the reference catalogue
// (GET /api/reference/root-causes), never the raw code.
import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  CAUSES,
  MERCHANT_A,
  OWNER,
  dict,
  findPanel,
  makeOrder,
  makeWorld,
  openApp,
  openerOf,
  ordersTable,
  switchTo,
} from './test/contractApi'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const [alpha, noEnglish] = CAUSES as [(typeof CAUSES)[number], (typeof CAUSES)[number]]
const UNKNOWN_CODE = 'T_CAUSE_NOT_IN_THE_CATALOGUE'

async function openPanel(rootCause: string | null, lang: 'vi' | 'en') {
  const world = makeWorld()
  const order = makeOrder(70, { rootCause })
  world.orders[MERCHANT_A] = [order]
  const app = await openApp({ path: ORDERS, signedInAs: OWNER, world, language: lang })
  const table = await ordersTable()
  await app.user.click(openerOf(table, order.orderId, lang))
  const panel = await findPanel(lang)
  const label = dict[lang].orders.detail.rootCause
  const term = [...panel.querySelectorAll('dt')].find((d) => (d.textContent ?? '').trim() === label)
  expect(term, `a field named ${label}`).toBeDefined()
  return { app, panel, value: () => (term!.nextElementSibling?.textContent ?? '').trim() }
}

describe('API AC-3 the cause in the detail panel', () => {
  it('API AC-3 Vietnamese shows nameVi and never the code', async () => {
    const { panel, value } = await openPanel(alpha.code, 'vi')
    await waitFor(() => expect(value()).toBe(alpha.nameVi))
    expect(panel.textContent).not.toContain(alpha.code)
  })

  it('API AC-3 English shows nameEn and never the code', async () => {
    const { panel, value } = await openPanel(alpha.code, 'en')
    await waitFor(() => expect(value()).toBe(alpha.nameEn))
    expect(panel.textContent).not.toContain(alpha.code)
  })

  it('API AC-3 English falls back to nameVi when nameEn is null', async () => {
    const { panel, value } = await openPanel(noEnglish.code, 'en')
    await waitFor(() => expect(value()).toBe(noEnglish.nameVi))
    expect(panel.textContent).not.toContain(noEnglish.code)
  })

  it('API AC-3 the name follows the language when it is switched with the panel open', async () => {
    const { app, value } = await openPanel(alpha.code, 'vi')
    await waitFor(() => expect(value()).toBe(alpha.nameVi))
    await switchTo(app, 'en')
    await waitFor(() => expect(screen.queryAllByText(alpha.nameEn!, { exact: false }).length).toBeGreaterThan(0))
  })

  for (const lang of ['vi', 'en'] as const) {
    it(`API AC-3 a null cause shows the dash (${lang})`, async () => {
      const { value } = await openPanel(null, lang)
      await waitFor(() => expect(value()).toBe(dict[lang].common.emptyValue))
    })

    it(`API AC-3 a code that is not in the catalogue shows the generic unknown-value text, not the code (${lang})`, async () => {
      const { panel, value } = await openPanel(UNKNOWN_CODE, lang)
      await waitFor(() => expect(value()).not.toBe(''))
      expect(value()).not.toBe(dict[lang].common.emptyValue)
      expect(value()).not.toContain(UNKNOWN_CODE)
      expect(panel.textContent).not.toContain(UNKNOWN_CODE)
      for (const cause of CAUSES) expect(value()).not.toBe(cause.nameVi)
    })
  }

  it('API AC-3 the catalogue is requested and answers 200', async () => {
    const { app } = await openPanel(alpha.code, 'vi')
    await waitFor(() => expect(app.callsTo('GET', '/api/reference/root-causes').length).toBeGreaterThan(0))
    expect(app.callsTo('GET', '/api/reference/root-causes')[0]!.status).toBe(200)
  })
})
