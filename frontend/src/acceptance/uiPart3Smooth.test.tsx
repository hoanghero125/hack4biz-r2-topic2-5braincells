// Part 3, screen E: moving between pages. A return visit shows its data at once, a hover warms the next page,
// and a new page starts with the focus on its title and the scroll at the top.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, OWNER, makeOverview, makeWorld, openApp, breakdown } from './test/contractApi'
import { dict } from './test/contractApi'
import { OWNER_ID, buildCaseWorld, casePath, N } from './test/caseWorld'
import { VI, main, navigation } from './test/ui'
import { FIRST_RENDER_MS } from './harness'

const FIRST = { timeout: FIRST_RENDER_MS }
const BASE = `/merchants/${MERCHANT_A}`
const t = dict.vi
const link = (name: string) => within(navigation()).getByRole('link', { name: new RegExp(`^${name}`) })

function worldWithOwed() {
  const world = makeWorld()
  world.overview[MERCHANT_A] = makeOverview(MERCHANT_A, { owed: breakdown(2_222_221, {}) })
  return world
}

describe('Part 3 E: moving between pages', () => {
  it('a return visit shows the data read before at once, while the refresh is still on its way', async () => {
    let overviewCalls = 0
    let release: () => void = () => undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    const app = await openApp({
      path: `${BASE}/overview`,
      signedInAs: OWNER,
      world: worldWithOwed(),
      hold: (call) => {
        if (call.path.endsWith('/overview') && ++overviewCalls > 1) return gate
        return undefined
      },
    })
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
    await app.go(`${BASE}/orders`)
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    await app.go(`${BASE}/overview`)
    expect(main().textContent).toContain('2.222.221')
    expect(screen.queryByText(t.overview.loading)).not.toBeInTheDocument()
    await waitFor(() => expect(overviewCalls).toBe(2))
    release()
  })

  it('hovering a side bar entry reads the first data of that page before it is opened', async () => {
    const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: worldWithOwed() })
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    app.calls.length = 0
    await app.user.hover(link(t.shell.nav.overview))
    await waitFor(() => expect(app.callsTo('GET', /\/overview$/)).toHaveLength(1))
    expect(app.pathname()).toBe(`${BASE}/orders`)
    // the page then opens on what was read
    await app.user.click(link(t.shell.nav.overview))
    await waitFor(() => expect(main().textContent).toContain('2.222.221'))
  })

  it('moves the focus to the title of the page that opened, and starts at the top', async () => {
    const app = await openApp({ path: `${BASE}/overview`, signedInAs: OWNER, world: worldWithOwed() })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, FIRST)
    main().scrollTop = 300
    await app.user.click(link(t.shell.nav.orders))
    const title = await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    await waitFor(() => expect(title).toHaveFocus())
    expect(main().scrollTop).toBe(0)
  })

  it('puts the focus on the title of a case file once it has loaded', async () => {
    const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    await app.go(casePath(N.awaitingSecond))
    const title = await screen.findByRole('heading', { level: 1, name: /T-ORD/ }, FIRST)
    await waitFor(() => expect(title).toHaveFocus())
  })
})
