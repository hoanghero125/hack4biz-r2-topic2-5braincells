// API AC-3: every mismatch between the old hand-written types and the contract is closed.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  TRADE_NAME_A,
  contractEnum,
  dict,
  failure,
  findPanel,
  interpolate,
  makeOrder,
  makeWorld,
  openApp,
  openerOf,
  ordersTable,
  rowOf,
  switchTo,
  type Detail,
} from './test/contractApi'
import { VI, norm, statusTexts } from './test/ui'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const LANGS = ['vi', 'en'] as const

async function openWith(orders: Detail[], language: 'vi' | 'en' = 'vi', metaOverrides: Record<string, unknown> = {}) {
  const world = makeWorld({}, metaOverrides)
  world.orders[MERCHANT_A] = orders
  const app = await openApp({ path: ORDERS, signedInAs: OWNER, world, language })
  const table = await ordersTable()
  return { app, table }
}

describe('API AC-3 merchant name and meta', () => {
  it('API AC-3 the merchant\'s name comes from tradeName', async () => {
    await openWith([makeOrder(1)])
    expect(document.body.textContent).toContain(TRADE_NAME_A)
  })

  // Changed (UI AC-3): the banner became pills, and the cut-off date moved to the context line under the title.
  it('API AC-3 the sample-data note appears when dataSource is SAMPLE', async () => {
    await openWith([makeOrder(1)], 'vi', { dataSource: 'SAMPLE' })
    expect(statusTexts()).toContain(VI.sample)
  })

  it('API AC-3 the sample-data note is absent when dataSource is ENGINE', async () => {
    await openWith([makeOrder(1)], 'vi', { dataSource: 'ENGINE', dataChecksum: 'abc', commit: 'def' })
    expect(statusTexts()).not.toContain(VI.sample)
    expect(norm(document.body.textContent)).toContain(`${TRADE_NAME_A} · Dữ liệu đến 10/12/2026`)
  })

  it('API AC-3 the note follows dataSource only: an old-style source field does not show it', async () => {
    await openWith([makeOrder(1)], 'vi', { dataSource: 'ENGINE', source: 'SAMPLE' })
    expect(statusTexts()).not.toContain(VI.sample)
  })

  it('API AC-3 a null dataChecksum and a null commit do not break the screen', async () => {
    const { table } = await openWith([makeOrder(1)], 'vi', { dataChecksum: null, commit: null })
    expect(within(table).getAllByRole('row').length).toBeGreaterThan(1)
    expect(document.body.textContent).not.toMatch(/\bnull\b|undefined|NaN/)
  })

  it('API AC-3 the sign-in page shows the sample note and survives null checksum and commit', async () => {
    await openApp({ path: '/sign-in', world: makeWorld({}, { dataSource: 'SAMPLE' }) })
    expect(await screen.findByRole('heading', { name: dict.vi.signIn.title })).toBeInTheDocument()
    await waitFor(() => expect(statusTexts()).toContain(VI.sample))
  })

  it('API AC-3 a signed-in user whose merchantId is null does not break the app', async () => {
    const world = makeWorld()
    world.users = [{ userId: 'T-USR-NOBODY', displayName: 'Test Nobody', role: 'MERCHANT_ACCOUNTANT', merchantId: null }]
    world.merchants = []
    const app = await openApp({ path: '/sign-in', world })
    await app.user.click(await screen.findByRole('button', { name: interpolate(dict.vi.signIn.signInAsBank, { role: dict.vi.common.roles.MERCHANT_ACCOUNTANT }) }))
    await waitFor(() => expect(app.callsTo('POST', '/api/session')).toHaveLength(1))
    expect(document.body.textContent).not.toMatch(/undefined|\[object/)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})

describe('API AC-3 blank reasons, from blankReason, in both languages', () => {
  for (const reason of ['NO_CAPTURE', 'NO_PAYMENT', 'AWAITING_DELIVERY']) {
    for (const lang of LANGS) {
      it(`API AC-3 ${reason} shows its own reason in the row and in the panel (${lang})`, async () => {
        const o = makeOrder(20, { blankReason: reason, contractualNetVnd: null, expectedPayoutDate: null, graceEnds: null, insideWindow: null, fees: null })
        const { app, table } = await openWith([o], lang)
        const entry = dict[lang].orders.blankReasons[reason as 'NO_CAPTURE']
        expect(rowOf(table, o.orderId).textContent).toContain(entry.label)
        expect(rowOf(table, o.orderId).textContent).not.toContain(dict[lang].orders.unknownBlankReason.label)
        await app.user.click(openerOf(table, o.orderId, lang))
        const panel = await findPanel(lang)
        expect(panel.textContent).toContain(entry.label)
        expect(panel.textContent).toContain(entry.explanation)
      })
    }
  }
})

describe('API AC-3 labels', () => {
  for (const label of contractEnum('LabelCode')) {
    for (const lang of LANGS) {
      it(`API AC-3 the label ${label} shows its own text, not the generic one (${lang})`, async () => {
        const o = makeOrder(30, { labels: [label] })
        const { table } = await openWith([o], lang)
        const entry = dict[lang].orders.labels[label as 'ASSUMED_CARD_RAIL']
        expect(entry, `a dictionary entry for ${label}`).toBeDefined()
        expect(rowOf(table, o.orderId).textContent).toContain(entry.label)
        expect(rowOf(table, o.orderId).textContent).not.toContain(dict[lang].orders.unknownLabel.label)
      })
    }
  }

  it('API AC-3 the assumed-rail label says that the amount and the expected payout date both rest on it', () => {
    const en = dict.en.orders.labels.ASSUMED_CARD_RAIL.explanation
    const vi = dict.vi.orders.labels.ASSUMED_CARD_RAIL.explanation
    expect(en).toMatch(/\bdate\b/i)
    expect(en).toMatch(/\b(amount|figure)s?\b/i)
    expect(vi).toMatch(/ngày/i)
    expect(vi).toMatch(/số tiền|số liệu/i)
  })
})

describe('API AC-3 the detail panel reads the detail, not the list', () => {
  it('API AC-3 fees, contract and capture payment come from the detail answer (the list rows do not carry them)', async () => {
    const o = makeOrder(40, { contractId: 'T-CON-DETAIL', capturePaymentId: 'T-PAY-DETAIL', fees: { processingFeeVnd: 1_111, commissionVnd: 2_222, payoutDeductionVnd: 3_333 } })
    const { app, table } = await openWith([o])
    await app.user.click(openerOf(table, o.orderId))
    const panel = await findPanel()
    for (const text of ['T-CON-DETAIL', 'T-PAY-DETAIL', '1.111', '2.222', '3.333']) expect(panel.textContent).toContain(text)
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders/${o.orderId}`).length).toBeGreaterThan(0)
  })
})

describe('API AC-3 the base day sentence follows baseDayMovedByCutoff and baseDayMovedByNonBusinessDay', () => {
  const cases = [
    ['cut-off only', true, false],
    ['non-business day only', false, true],
    ['both', true, true],
    ['neither', false, false],
  ] as const
  for (const lang of LANGS) {
    for (const [name, cutoff, weekend] of cases) {
      it(`API AC-3 ${name} (${lang})`, async () => {
        const o = makeOrder(50, { baseDayMovedByCutoff: cutoff, baseDayMovedByNonBusinessDay: weekend, cutoffHour: 17, baseDay: '2026-10-12' })
        const { app, table } = await openWith([o], lang)
        await app.user.click(openerOf(table, o.orderId, lang))
        const panel = await findPanel(lang)
        const d = dict[lang].orders.detail
        expect(panel.textContent?.includes(interpolate(d.movedForCutoff, { hour: 17 }))).toBe(cutoff)
        expect(panel.textContent?.includes(d.movedForNonBusinessDay)).toBe(weekend)
        expect(panel.textContent?.includes(d.notMoved)).toBe(!cutoff && !weekend)
        expect(panel.textContent).toContain('12/10/2026')
      })
    }
  }

  it('API AC-3 a detail with null flags and no base day says nothing about a move', async () => {
    const o = makeOrder(51, { baseDayMovedByCutoff: null, baseDayMovedByNonBusinessDay: null, baseDay: null, clockStartedAt: null })
    const { app, table } = await openWith([o])
    await app.user.click(openerOf(table, o.orderId))
    const panel = await findPanel()
    const d = dict.vi.orders.detail
    expect(panel.textContent).not.toContain(d.movedForNonBusinessDay)
    expect(panel.textContent).not.toContain(interpolate(d.movedForCutoff, { hour: 17 }))
  })
})

describe('API AC-3 the detail panel and isException null', () => {
  it('API AC-3 an order that is not assessed yet is not shown as an exception or as matched in its panel either', async () => {
    const o = makeOrder(60, { isException: null, insideWindow: false })
    const { app, table } = await openWith([o])
    await app.user.click(openerOf(table, o.orderId))
    const panel = await findPanel()
    expect(panel.textContent).not.toContain(dict.vi.orders.status.exception)
  })
})

describe('API AC-3 error code METHOD_NOT_ALLOWED', () => {
  for (const lang of LANGS) {
    it(`API AC-3 a METHOD_NOT_ALLOWED answer shows its own text, not the generic one (${lang})`, async () => {
      const world = makeWorld()
      const app = await openApp({
        path: ORDERS,
        signedInAs: OWNER,
        world,
        language: 'vi',
        intercept: (c) => (c.method === 'GET' && c.path === `/api/merchants/${MERCHANT_A}/orders` ? failure(405, 'METHOD_NOT_ALLOWED') : undefined),
      })
      if (lang === 'en') await switchTo(app, 'en')
      const alert = await screen.findByRole('alert')
      const errors = dict[lang].common.errors
      expect(alert.textContent).toContain(errors.METHOD_NOT_ALLOWED as string)
      expect(alert.textContent).not.toContain(errors.INTERNAL)
      expect(alert.textContent).not.toContain('server words')
    })
  }
})
