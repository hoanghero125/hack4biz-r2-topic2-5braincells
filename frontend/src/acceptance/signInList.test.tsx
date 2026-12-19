// The sign-in list is grouped by business, searchable, and works from the keyboard.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fixtureUsers } from '../api/fixtures/data'
import { FIRST_RENDER_MS, interpolate, dict, setup, signInName } from './harness'
import { MERCHANT_A, makeWorld, openApp } from './test/contractApi'

const FIRST = { timeout: FIRST_RENDER_MS }
const t = dict.vi

async function chooser(language: 'vi' | 'en' = 'vi') {
  const h = await setup({ path: '/sign-in', language })
  const search = await screen.findByRole('searchbox', {}, FIRST)
  await screen.findAllByRole('button', { name: /Đăng nhập:|Sign in:/ }, FIRST)
  return { h, search }
}
const names = () => screen.getAllByRole('button', { name: /Đăng nhập:|Sign in:/ }).map((b) => b.getAttribute('aria-label'))

describe('the sign-in list', () => {
  it('the search box has the focus on load', async () => {
    const { search } = await chooser()
    expect(search).toHaveFocus()
  })

  it('the bank staff account sits in its own group, first; every business has a group with a heading', async () => {
    await chooser()
    const headings = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)
    expect(headings[0]).toBe(t.signIn.bankGroup)
    for (const id of new Set(fixtureUsers.map((u) => u.merchantId).filter(Boolean))) {
      expect(headings).toContain(interpolate(t.signIn.business, { id: id as string }))
    }
    const bankGroup = screen.getByRole('region', { name: t.signIn.bankGroup })
    expect(within(bankGroup).getAllByRole('button')).toHaveLength(fixtureUsers.filter((u) => u.role === 'BANK_STAFF').length)
    const m1 = screen.getByRole('region', { name: interpolate(t.signIn.business, { id: 'FXT-MER-001' }) })
    expect(within(m1).getAllByRole('button')).toHaveLength(2)
  })

  it('typing filters by account name, by role (without the accents) and by business', async () => {
    const { h, search } = await chooser()
    await h.user.type(search, 'minh')
    expect(names()).toEqual([signInName('FXT-USR-ACCT')])
    await h.user.clear(search)
    await h.user.type(search, 'ke toan')
    expect(names()).toHaveLength(fixtureUsers.filter((u) => u.role === 'MERCHANT_ACCOUNTANT').length)
    await h.user.clear(search)
    await h.user.type(search, 'MER-002')
    expect(names()).toEqual([signInName('FXT-USR-SECOND')])
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(1)
  })

  it('a search that matches nothing says so, with the text searched', async () => {
    const { h, search } = await chooser()
    await h.user.type(search, 'zzz')
    expect(screen.queryAllByRole('button', { name: /Đăng nhập:/ })).toHaveLength(0)
    expect(screen.getByText(interpolate(t.signIn.noMatch, { query: 'zzz' }))).toBeInTheDocument()
  })

  it('the arrow keys move between the search box and the accounts, and Enter signs in', async () => {
    const { h, search } = await chooser()
    await h.user.keyboard('{ArrowDown}')
    const all = screen.getAllByRole('button', { name: /Đăng nhập:/ })
    expect(all[0]).toHaveFocus()
    await h.user.keyboard('{ArrowDown}')
    expect(all[1]).toHaveFocus()
    await h.user.keyboard('{ArrowUp}{ArrowUp}')
    expect(search).toHaveFocus()
    await h.user.keyboard('{ArrowDown}{ArrowDown}{Enter}')
    await waitFor(() => expect(h.callsTo('POST', '/api/session')).toHaveLength(1), FIRST)
  })

  it('a row shows the role in the language shown, not a chip and not the person; its name carries the role and the business', async () => {
    await chooser()
    const row = screen.getByRole('button', { name: signInName('FXT-USR-ACCT') })
    expect(row.textContent).toBe(t.common.roles.MERCHANT_ACCOUNTANT)
    expect(row.querySelector('span.rounded-full')).toBeNull()
    const bank = screen.getByRole('button', { name: signInName('FXT-USR-BANK') })
    expect(bank.textContent).toBe(t.common.roles.BANK_STAFF)
  })

  it('two accounts with one role in one business show the person\'s name as a second line and in the accessible name; a role alone stays plain', async () => {
    const world = makeWorld()
    world.users = [
      { userId: 'T-USR-ACC1', displayName: 'Test Accountant One', role: 'MERCHANT_ACCOUNTANT', merchantId: MERCHANT_A },
      { userId: 'T-USR-ACC2', displayName: 'Test Accountant Two', role: 'MERCHANT_ACCOUNTANT', merchantId: MERCHANT_A },
      { userId: 'T-USR-OWN', displayName: 'Test Owner', role: 'MERCHANT_OWNER', merchantId: MERCHANT_A },
    ]
    await openApp({ path: '/sign-in', world })
    const accountant = t.common.roles.MERCHANT_ACCOUNTANT
    const two = await screen.findByRole('button', { name: `Đăng nhập: ${accountant}, ${MERCHANT_A}, Test Accountant Two` }, FIRST)
    expect(two.textContent).toBe(`${accountant}Test Accountant Two`)
    expect(screen.getByRole('button', { name: `Đăng nhập: ${accountant}, ${MERCHANT_A}, Test Accountant One` })).toBeInTheDocument()
    const owner = screen.getByRole('button', { name: `Đăng nhập: ${t.common.roles.MERCHANT_OWNER}, ${MERCHANT_A}` })
    expect(owner.textContent).toBe(t.common.roles.MERCHANT_OWNER)
  })

  it('the search box has a visible label', async () => {
    const { search } = await chooser()
    const label = document.querySelector(`label[for="${search.id}"]`)!
    expect(label.textContent).toBe(t.signIn.searchLabel)
    expect(label.className).not.toContain('sr-only')
  })

  it('in English the headings, the search and the roles read in English', async () => {
    const e = dict.en
    await chooser('en')
    expect(screen.getByRole('searchbox', { name: e.signIn.searchLabel })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 3, name: e.signIn.bankGroup })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 3, name: interpolate(e.signIn.business, { id: 'FXT-MER-001' }) })).toBeInTheDocument()
  })
})
