// While data is on its way a block shows a skeleton shaped like its content; a hidden status still says it is loading.
import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ACCOUNTANT, M1, ORDERS_PATH, setup, type Call } from './harness'

const t = {
  loading: 'Đang tải',
}

function held(match: RegExp) {
  let release: () => void = () => undefined
  const gate = new Promise<void>((resolve) => (release = resolve))
  const intercept = (call: Call) => (match.test(call.path) ? gate.then(() => undefined) : undefined)
  return { intercept, release }
}

/** The text of every element that shows the word "loading" without being hidden from the eye. */
function visibleLoadingText(): string[] {
  return [...document.querySelectorAll('main *')]
    .filter((el) => el.children.length === 0 && new RegExp(t.loading).test(el.textContent ?? ''))
    .filter((el) => !el.closest('.sr-only'))
    .map((el) => el.textContent ?? '')
}

describe('skeletons', () => {
  it('the overview shows skeletons in its cards, its channel table, its donut and its calendar', async () => {
    const { intercept, release } = held(/\/api\/merchants\/[^/]+\/(overview|measures|orders)$/)
    await setup({ path: `/merchants/${M1}/overview`, signedInAs: ACCOUNTANT, intercept })
    await waitFor(() => expect(document.querySelectorAll('[data-skeleton]').length).toBeGreaterThanOrEqual(3))
    const kinds = new Set([...document.querySelectorAll('[data-skeleton]')].map((el) => el.getAttribute('data-skeleton')))
    expect(kinds.has('table')).toBe(true)
    expect(kinds.has('donut')).toBe(true)
    expect(kinds.has('tiles')).toBe(true)
    expect(visibleLoadingText()).toEqual([])
    expect(screen.getAllByRole('status').length).toBeGreaterThan(0)
    release()
  })

  it('the orders list shows a table-shaped skeleton and no bare loading text', async () => {
    const { intercept, release } = held(/\/api\/merchants\/[^/]+\/orders$/)
    await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, intercept })
    await waitFor(() => expect(document.querySelector('[data-skeleton="table"]')).not.toBeNull())
    expect(visibleLoadingText()).toEqual([])
    expect(screen.getAllByRole('status').some((s) => /Đang tải/.test(s.textContent ?? ''))).toBe(true)
    release()
  })

  it('the case file shows a skeleton of its two columns while the order is read', async () => {
    const { intercept, release } = held(/\/api\/merchants\/[^/]+\/orders\/[^/]+$/)
    await setup({ path: `${ORDERS_PATH}/FXT-ORD-0013`, signedInAs: ACCOUNTANT, intercept })
    await waitFor(() => expect(document.querySelector('[data-skeleton="case"]')).not.toBeNull())
    expect(visibleLoadingText()).toEqual([])
    release()
  })
})
