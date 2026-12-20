// Moving between pages. A return visit shows its data at once, a hover warms the next page,
// a refresh that fails is said quietly, and a new page starts with the focus on its title and the scroll at the top.
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, OWNER, breakdown, failure, makeOverview, makeWorld, openApp, ordersTable } from './test/contractApi'
import { dict } from './test/contractApi'
import { OWNER_ID, buildCaseWorld, casePath, N } from './test/caseWorld'
import { VI, installDialogPolyfill, main, navigation } from './test/ui'
import { FRESH_MS } from '../dataCache'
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

beforeAll(installDialogPolyfill)
afterEach(() => vi.restoreAllMocks())

/** Lets the clock run past the time an entry counts as just read. */
const afterFreshWindow = () => vi.spyOn(Date, 'now').mockReturnValue(Date.now() + FRESH_MS + 1000)

describe('moving between pages', () => {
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
    afterFreshWindow()
    await app.go(`${BASE}/overview`)
    expect(main().textContent).toContain('2.222.221')
    expect(screen.queryByText(t.overview.loading)).not.toBeInTheDocument()
    await waitFor(() => expect(overviewCalls).toBe(2))
    release()
  })

  it('does not read a page again when it was read less than ten seconds ago', async () => {
    const app = await openApp({ path: `${BASE}/overview`, signedInAs: OWNER, world: worldWithOwed() })
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
    await app.go(`${BASE}/orders`)
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    app.calls.length = 0
    await app.go(`${BASE}/overview`)
    expect(main().textContent).toContain('2.222.221')
    expect(app.callsTo('GET', /\/overview$/)).toHaveLength(0)
  })

  it('a hover on a side bar entry reads the first data of that page after a short pause, before it is opened', async () => {
    const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: worldWithOwed() })
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    app.calls.length = 0
    // Dispatched at once, so no time passes before the check that nothing was read on arrival.
    fireEvent.mouseEnter(link(t.shell.nav.overview))
    expect(app.callsTo('GET', /\/overview$/)).toHaveLength(0)
    await waitFor(() => expect(app.callsTo('GET', /\/overview$/)).toHaveLength(1))
    expect(app.pathname()).toBe(`${BASE}/orders`)
    await app.user.click(link(t.shell.nav.overview))
    await waitFor(() => expect(main().textContent).toContain('2.222.221'))
  })

  it('a pointer that only passes over an entry reads nothing', async () => {
    const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: worldWithOwed() })
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    app.calls.length = 0
    // In and out with no time between them: the pointer never rests on the entry.
    fireEvent.mouseEnter(link(t.shell.nav.overview))
    fireEvent.mouseLeave(link(t.shell.nav.overview))
    await new Promise((r) => setTimeout(r, 250))
    expect(app.callsTo('GET', /\/overview$/)).toHaveLength(0)
  })

  it('keyboard focus on an entry reads nothing, and neither does a hover on the entries with long reads', async () => {
    const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: worldWithOwed() })
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    await ordersTable()
    app.calls.length = 0
    act(() => link(t.shell.nav.overview).focus())
    await app.user.hover(link(t.shell.nav.proposals))
    await app.user.hover(link(t.shell.nav.watching))
    await new Promise((r) => setTimeout(r, 250))
    // what a page reads when it opens (the lists, the overview, the measures), not the counts in the side bar
    const pageReads = app.calls.filter((c) => c.method === 'GET' && (/(overview|measures)$/.test(c.path) || ['25', '100'].includes(c.params.get('pageSize') ?? '')))
    expect(pageReads.map((c) => c.url)).toEqual([])
  })

  it('a refresh that fails on the server leaves the data on the page and says so, with a way to try again', async () => {
    let failing = false
    const app = await openApp({
      path: `${BASE}/overview`,
      signedInAs: OWNER,
      world: worldWithOwed(),
      intercept: (call) => (failing && call.path.endsWith('/overview') ? failure(500, 'INTERNAL') : undefined),
    })
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
    await app.go(`${BASE}/orders`)
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    afterFreshWindow()
    failing = true
    await app.go(`${BASE}/overview`)
    const message = await screen.findByText(t.shell.refreshFailed.message, undefined, FIRST)
    expect(message.closest('[role="status"]')).not.toBeNull()
    expect(main().textContent).toContain('2.222.221')
    failing = false
    await app.user.click(screen.getByRole('button', { name: t.shell.refreshFailed.retry }))
    await waitFor(() => expect(screen.queryByText(t.shell.refreshFailed.message)).not.toBeInTheDocument())
    expect(main().textContent).toContain('2.222.221')
    // the button that was pressed is gone: the focus goes to the title of the page
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: t.overview.title })).toHaveFocus())
  })

  it('a refresh that is refused (403) shows the error and not the data held from before', async () => {
    let refuse = false
    const app = await openApp({
      path: `${BASE}/overview`,
      signedInAs: OWNER,
      world: worldWithOwed(),
      intercept: (call) => (refuse && call.path.endsWith('/overview') ? failure(403, 'FORBIDDEN_MERCHANT') : undefined),
    })
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
    await app.go(`${BASE}/orders`)
    await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    afterFreshWindow()
    refuse = true
    await app.go(`${BASE}/overview`)
    await waitFor(() => expect(screen.getAllByRole('alert').length).toBeGreaterThan(0), FIRST)
    expect(main().textContent).not.toContain('2.222.221')
    expect(screen.queryByText(t.shell.refreshFailed.message)).not.toBeInTheDocument()
  })

  it('the screen that is leaving cannot read the address of the one that is coming', async () => {
    const real = document.startViewTransition
    const pending: (() => void)[] = []
    document.startViewTransition = ((update: () => Promise<void> | void) => {
      const done = new Promise<void>((resolve) => {
        pending.push(() => void Promise.resolve(update()).then(resolve))
      })
      return { ready: done, finished: done, updateCallbackDone: done, skipTransition: () => undefined }
    }) as unknown as typeof document.startViewTransition
    window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => undefined, removeEventListener: () => undefined })) as unknown as typeof window.matchMedia
    try {
      const app = await openApp({ path: `${BASE}/work?kind=LOSS&page=2`, signedInAs: OWNER, world: worldWithOwed() })
      await screen.findByRole('heading', { level: 1, name: t.work.title }, FIRST)
      await waitFor(() => expect(app.callsTo('GET', /\/findings$/).length).toBeGreaterThan(0))
      await new Promise((r) => setTimeout(r, 50))
      app.calls.length = 0
      await app.go(`${BASE}/orders`)
      // the old page is still on show and the swap has not happened yet: the old page must not have asked again
      await new Promise((r) => setTimeout(r, 100))
      expect(screen.getByRole('heading', { level: 1, name: t.work.title })).toBeInTheDocument()
      expect(app.callsTo('GET', /\/findings$/).filter((c) => c.params.get('pageSize') === '25').map((c) => c.url)).toEqual([])
      act(() => pending.forEach((p) => p()))
      await screen.findByRole('heading', { level: 1, name: t.orders.title }, FIRST)
    } finally {
      document.startViewTransition = real
    }
  })

  it('the page that is leaving is not mounted again while the cross-fade waits: same table, no new read', async () => {
    const real = document.startViewTransition
    const pending: (() => void)[] = []
    document.startViewTransition = ((update: () => Promise<void> | void) => {
      const done = new Promise<void>((resolve) => {
        pending.push(() => void Promise.resolve(update()).then(resolve))
      })
      return { ready: done, finished: done, updateCallbackDone: done, skipTransition: () => undefined }
    }) as unknown as typeof document.startViewTransition
    window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => undefined, removeEventListener: () => undefined })) as unknown as typeof window.matchMedia
    try {
      const app = await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: worldWithOwed() })
      const table = await ordersTable()
      await new Promise((r) => setTimeout(r, 50))
      app.calls.length = 0
      await app.go(`${BASE}/overview`)
      await new Promise((r) => setTimeout(r, 150))
      expect(await ordersTable(), 'the same table node, not a new one').toBe(table)
      expect(app.callsTo('GET', /\/orders$/).map((c) => c.url), 'no new read of the orders').toEqual([])
      act(() => pending.forEach((p) => p()))
      await screen.findByRole('heading', { level: 1, name: t.overview.title }, FIRST)
    } finally {
      document.startViewTransition = real
    }
  })

  it('a page brought back from the browser\'s memory reads its data again; a plain pageshow does not', async () => {
    const app = await openApp({ path: `${BASE}/overview`, signedInAs: OWNER, world: worldWithOwed() })
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
    const overviewReads = () => app.callsTo('GET', /\/overview$/).length
    const show = (persisted: boolean) => act(() => void window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted })))
    await new Promise((r) => setTimeout(r, 50))
    app.calls.length = 0
    show(false)
    await new Promise((r) => setTimeout(r, 100))
    expect(overviewReads()).toBe(0)
    show(true)
    await waitFor(() => expect(overviewReads()).toBeGreaterThan(0), FIRST)
    await waitFor(() => expect(main().textContent).toContain('2.222.221'), FIRST)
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
