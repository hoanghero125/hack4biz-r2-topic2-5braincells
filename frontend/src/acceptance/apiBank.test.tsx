// API AC-4: a bank user is never sent to a merchant's Orders screen. After sign-in they land on /bank,
// a plain list of the merchants by trade name with a line that the summary will open from there.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  BANK,
  MERCHANT_A,
  OWNER,
  TRADE_NAME_A,
  TRADE_NAME_B,
  dict,
  makeConsent,
  makeWorld,
  openApp,
  signInViaChooser,
  switchTo,
} from './test/contractApi'
import { FIRST_RENDER_MS } from './harness'

const tradeNames = [TRADE_NAME_A, TRADE_NAME_B]
const ordersCalls = (calls: { path: string }[]) => calls.filter((c) => /\/orders/.test(c.path))

async function signInAsBank(language: 'vi' | 'en' = 'vi') {
  const app = await openApp({ path: '/sign-in', language })
  await signInViaChooser(app, BANK, language)
  await waitFor(() => expect(app.pathname()).toBe('/bank'))
  return app
}

describe('API AC-4 the bank landing page', () => {
  it('API AC-4 after sign-in a bank user lands on /bank', async () => {
    const app = await signInAsBank()
    expect(app.pathname()).toBe('/bank')
  })

  it('API AC-4 the page lists every merchant GET /api/merchants returned, by trade name', async () => {
    const app = await signInAsBank()
    for (const name of tradeNames) expect(await screen.findByText(name, { exact: false })).toBeInTheDocument()
    expect(app.callsTo('GET', '/api/merchants').length).toBeGreaterThan(0)
  })

  // Changed (UI AC-32, S5): a merchant that has not consented (`sharedWithBank` false, the stand-in's default) stays plain text;
  // one that has consented is a link to its summary. The next test covers the link.
  it('API AC-4 the trade names of merchants that have not consented are plain text: no link and no button carries one', async () => {
    await signInAsBank()
    await screen.findByText(TRADE_NAME_A, { exact: false })
    for (const name of tradeNames) {
      expect(screen.queryAllByRole('link', { name: new RegExp(name) })).toEqual([])
      expect(screen.queryAllByRole('button', { name: new RegExp(name) })).toEqual([])
      const el = screen.getByText(name, { exact: false })
      expect(el.closest('a, button, [role=link], [role=button]')).toBeNull()
    }
  })

  it('UI AC-32 a merchant that consented is a link to its summary, and the one that did not stays plain text', async () => {
    const world = makeWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    const app = await openApp({ path: '/sign-in', world })
    await signInViaChooser(app, BANK)
    const link = await screen.findByRole('link', { name: new RegExp(TRADE_NAME_A) })
    expect(link).toHaveAttribute('href', `/bank/merchants/${MERCHANT_A}`)
    expect(screen.queryAllByRole('link', { name: new RegExp(TRADE_NAME_B) })).toEqual([])
    expect(screen.getByText(TRADE_NAME_B, { exact: false }).closest('a, button')).toBeNull()
  })

  for (const lang of ['vi', 'en'] as const) {
    it(`API AC-4 one line says the merchant summary will open from this list (${lang})`, async () => {
      const app = await signInAsBank('vi')
      await screen.findByText(TRADE_NAME_A, { exact: false })
      if (lang === 'en') await switchTo(app, 'en')
      const main = screen.getByRole('main')
      const sentences = [...main.querySelectorAll('p')]
        .map((p) => (p.textContent ?? '').trim())
        .filter((s) => s.length >= 20 && !tradeNames.some((n) => s.includes(n)))
      expect(sentences.length, 'a sentence on the page besides the list').toBeGreaterThan(0)
      expect(sentences.every((s) => !/undefined|\[object/.test(s))).toBe(true)
      expect(main.querySelector('h1, h2'), 'a heading').not.toBeNull()
    })
  }

  it('API AC-4 the page has its own text in Vietnamese and in English', async () => {
    const app = await signInAsBank('vi')
    await screen.findByText(TRADE_NAME_A, { exact: false })
    const vi = screen.getByRole('main').textContent ?? ''
    await switchTo(app, 'en')
    await waitFor(() => expect(screen.getByRole('main').textContent).not.toBe(vi))
    const en = screen.getByRole('main').textContent ?? ''
    for (const name of tradeNames) expect(en).toContain(name)
    expect(en.replace(TRADE_NAME_A, '').replace(TRADE_NAME_B, '')).not.toBe(vi.replace(TRADE_NAME_A, '').replace(TRADE_NAME_B, ''))
  })

  it('API AC-4 the page copes with no merchants at all', async () => {
    const world = makeWorld()
    world.merchants = []
    const app = await openApp({ path: '/sign-in', world })
    await signInViaChooser(app, BANK)
    await waitFor(() => expect(app.pathname()).toBe('/bank'))
    expect(screen.getByRole('main')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/undefined|\[object/)
  })
})

describe('API AC-4 no request of a bank user answers 403', () => {
  it('API AC-4 on arrival no merchant\'s orders are requested and nothing answers 4xx or 5xx', async () => {
    const app = await signInAsBank()
    await screen.findByText(TRADE_NAME_A, { exact: false })
    expect(ordersCalls(app.calls)).toEqual([])
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
    expect(app.calls.filter((c) => c.status === 403)).toEqual([])
  })

  it('API AC-4 a bank user who is already signed in and opens / is sent to /bank, not to Orders', async () => {
    const app = await openApp({ path: '/', signedInAs: BANK })
    await waitFor(() => expect(app.pathname()).toBe('/bank'))
    await screen.findByText(TRADE_NAME_A, { exact: false })
    expect(ordersCalls(app.calls)).toEqual([])
    expect(app.calls.filter((c) => c.status === 403)).toEqual([])
  })

  it('API AC-4 a bank user with a session who opens /bank sees the page', async () => {
    const signed = await openApp({ path: '/bank', signedInAs: BANK })
    expect(await screen.findByText(TRADE_NAME_A, { exact: false })).toBeInTheDocument()
    expect(signed.pathname()).toBe('/bank')
  })

  it('API AC-4 an unsigned visitor at /bank is sent to the chooser', async () => {
    const app = await openApp({ path: '/bank' })
    expect(await screen.findByRole('heading', { name: dict.vi.signIn.title })).toBeInTheDocument()
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
  })

  // Changed (UI AC-9): a merchant user lands on their Overview; the Orders screen is one click away.
  it('API AC-4 a merchant user still lands on their own merchant screen, and never on /bank', async () => {
    const app = await openApp({ path: '/sign-in' })
    await signInViaChooser(app, OWNER)
    await waitFor(() => expect(app.pathname()).toBe(`/merchants/${MERCHANT_A}/overview`))
    expect(await screen.findByRole('heading', { level: 1, name: dict.vi.overview.title }, { timeout: FIRST_RENDER_MS })).toBeInTheDocument()
    await app.go(`/merchants/${MERCHANT_A}/orders`)
    expect(within(await screen.findByRole('table', {}, { timeout: FIRST_RENDER_MS })).getAllByRole('row').length).toBeGreaterThan(1)
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })
})
