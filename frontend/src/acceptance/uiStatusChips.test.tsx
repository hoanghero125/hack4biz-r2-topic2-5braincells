// Presentation of the status chips: one component, one meaning and one colour each, and the state shown once.
import { cleanup, screen } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { openApp } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath } from './test/caseWorld'
import { installDialogPolyfill, main } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

async function openCase(n: number) {
  await openApp({ path: casePath(n), signedInAs: OWNER_ID, world: buildCaseWorld() })
  await screen.findByRole('heading', { level: 1 }, { timeout: 5000 })
}

/** The chip that carries `text` (the one with the pill shape), with the tone it declares. */
async function toneOf(text: string): Promise<string | null> {
  const chips = await screen.findAllByText(text, { exact: true })
  const chip = chips.find((el) => el.hasAttribute('data-tone'))
  expect(chip, `a status chip reading "${text}"`).toBeDefined()
  return chip!.getAttribute('data-tone')
}

describe('status chips: one colour for one meaning', () => {
  it('a book error is a problem, not a success', async () => {
    await openCase(N.books)
    const tone = await toneOf('Sai lệch sổ sách')
    expect(tone).toBe('problem')
  })

  it('a book error is neither red nor green: a filled grey chip with dark text', async () => {
    await openCase(N.books)
    await toneOf('Sai lệch sổ sách')
    const chip = (await screen.findAllByText('Sai lệch sổ sách', { exact: true })).find((el) => el.hasAttribute('data-tone'))!
    expect(chip.className).toMatch(/\bbg-flag-bg\b/)
    expect(chip.className).toMatch(/\btext-text\b/)
    expect(chip.className).not.toMatch(/danger|\bok-|accent/)
  })

  it('money still owed is amber, the action tone', async () => {
    await openCase(N.loss)
    expect(await toneOf('Thiếu hụt')).toBe('action')
  })

  it('a matched order is the only kind that is green', async () => {
    await openCase(N.matched)
    expect(await toneOf('Khớp')).toBe('ok')
  })

  it('money held for the customer is neither green nor amber', async () => {
    await openCase(N.excess)
    expect(await toneOf('Thu thừa')).toBe('customer')
  })

  it('money on its way is neutral', async () => {
    await openCase(N.watching)
    expect(await toneOf('Phải thu trong hạn')).toBe('neutral')
  })

  it('an approved proposal is green', async () => {
    await openCase(N.approved)
    expect(await toneOf('Đã duyệt')).toBe('ok')
  })

  it('a proposal waiting for approval is amber, the action tone: a person has to act', async () => {
    await openCase(N.loss)
    expect(await toneOf('Chờ duyệt')).toBe('action')
  })
})

describe('the proposal state is shown once on the case file', () => {
  it('"Chờ duyệt" appears once, in the proposal card', async () => {
    await openCase(N.loss)
    await screen.findAllByText('Chờ duyệt', { exact: true })
    const hits = screen.getAllByText('Chờ duyệt', { exact: true })
    expect(hits).toHaveLength(1)
    expect(hits[0]!.closest('aside')).not.toBeNull()
    cleanup()
  })

  it('a case with no proposal still shows its finding state in the header', async () => {
    await openCase(N.needsDetermination)
    expect(main().textContent).toContain('Chờ quyết định')
  })
})

describe('the reject button', () => {
  it('has a border at rest and is quieter than approve', async () => {
    await openCase(N.loss)
    const reject = await screen.findByRole('button', { name: 'Trả lại' })
    const approve = screen.getByRole('button', { name: 'Duyệt' })
    expect(reject.className).toMatch(/border-rule-strong/)
    expect(reject.className).not.toMatch(/bg-accent/)
    expect(approve.className).toMatch(/bg-accent/)
  })
})
