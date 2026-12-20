// Strings and readers for the demo-screen tests. The Vietnamese texts are the ones the acceptance
// criteria and the design name; they are written out here so that a test states what the user reads,
// not which dictionary key holds it.
import { screen, waitFor, within } from '@testing-library/react'
import { expect } from 'vitest'
import { dict } from './contractApi'

/** Waits until the page's text, as a reader would read it, holds `text` (it may be split over several elements). */
export async function waitForPageText(text: string): Promise<void> {
  await waitFor(() => expect(norm(document.body.textContent)).toContain(text))
}

export const VI = {
  overviewTitle: 'Tổng quan đối soát',
  navOverview: 'Tổng quan',
  navOrders: 'Đơn hàng',
  aiOff: 'Trợ lý AI đang tắt · số liệu tính theo quy tắc đối soát',
  sample: 'Dữ liệu mẫu · thao tác không được lưu',
  signOut: 'Đăng xuất',
  cards: ['Phải thu theo hợp đồng', 'Đã thu', 'Thiếu hụt', 'Thu thừa phải trả khách'],
  work: 'Việc cần làm',
  tabs: { all: 'Tất cả', excess: 'Thu thừa', loss: 'Thiếu hụt', books: 'Sai lệch sổ sách' },
  seeAll: 'Xem tất cả',
  orderState: 'Đơn theo tình trạng',
  matched: 'Đã đối soát khớp',
  onTheWay: 'Phải thu trong hạn',
  needsAction: 'Cần xử lý',
  channelMatch: 'Tỷ lệ khớp theo kênh',
  calendar: 'Lịch thu tiền dự kiến',
  cutoffDay: 'ngày chốt số liệu',
  retry: 'Thử lại',
  emptyWork: 'Không có việc nào cần làm.',
  emptyCalendar: 'Không có khoản phải thu nào trong hạn.',
  loading: 'Đang tải',
  decide: 'Quyết định',
  openCase: 'Mở hồ sơ',
  viewProposal: 'Xem đề xuất',
}
export const EN = { navOverview: 'Overview', navOrders: 'Orders' }

/** The labels a figure's part carries (design, section 3), lower case. */
export const LABEL_TEXT = {
  PROJECTION: 'tạm tính',
  ASSUMED_CARD_RAIL: 'giả định',
  CONFLICTING_EVIDENCE: 'chứng từ mâu thuẫn',
  REPORTING_CONVENTION: 'quy ước báo cáo',
} as const

/** The kind chips: the tab names of the work list. */
export const KIND_TEXT = { EXCESS: VI.tabs.excess, LOSS: VI.tabs.loss, BOOKKEEPING: VI.tabs.books } as const

/** Text as a reader sees it: no-break spaces and runs of spaces become one space. */
// eslint-disable-next-line no-irregular-whitespace -- the class holds the no-break spaces the formatter may print
export const norm = (s: string | null | undefined): string => (s ?? '').replace(/[  ]/g, ' ').replace(/\s+/g, ' ').trim()
export const textOf = (el: Element | null | undefined): string => norm(el?.textContent)

/** `1234567` -> `1.234.567 ₫`, independent of the product's formatter. */
export const money = (amount: number): string => `${String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, '.')} ₫`

/** The nearest ancestor (or the element itself) for which `test` is true. */
export function climb(from: Element, test: (el: Element) => boolean): Element | null {
  for (let el: Element | null = from; el; el = el.parentElement) if (test(el)) return el
  return null
}

export function main(): HTMLElement {
  return screen.getByRole('main')
}

export const navigation = (lang: 'vi' | 'en' = 'vi'): HTMLElement => screen.getByRole('navigation', { name: dict[lang].shell.navigationLabel })

/** Texts of every `role="status"` element on the page. */
export const statusTexts = (): string[] => screen.queryAllByRole('status').map(textOf)

/**
 * The block of a card or section that holds `title`: the smallest ancestor of the title that also holds `probe`.
 * `probe` is something only that block has (a tablist, a table, a pressed button, a money figure).
 */
export function blockOf(title: string, probe: (el: Element) => boolean, root: HTMLElement = main()): HTMLElement {
  const label = within(root)
    .getAllByText(title, { exact: true })
    .find((el) => climb(el, (a) => a !== el && probe(a)) !== null)
  if (!label) throw new Error(`no block titled "${title}" holding what was asked for`)
  return climb(label, (a) => a !== label && probe(a)) as HTMLElement
}

export const holdsMoney = (el: Element): boolean => /\d ₫/.test(textOf(el))
export const holdsTable = (el: Element): boolean => el.querySelector('table, [role="table"]') !== null
export const holdsTablist = (el: Element): boolean => el.querySelector('[role="tablist"]') !== null
export const holdsPressedButton = (el: Element): boolean => el.querySelector('button[aria-pressed]') !== null
export const holdsImg = (el: Element): boolean => el.querySelector('[role="img"], svg[role="img"]') !== null

/**
 * The card of one of the four summary figures: the smallest block with the title and a money figure.
 * Not a table nor a block inside one: a column header of the same name ("Thiếu hụt") is not the card.
 */
export function cardOf(title: string): HTMLElement {
  return blockOf(title, (el) => holdsMoney(el) && el.closest('table') === null && el.querySelectorAll('[role="tablist"], table').length === 0)
}

/**
 * jsdom has no `showModal` or `close` on `<dialog>`. A browser opens a modal dialog with `showModal()` and
 * closes it with `close()`; this stand-in does the same to the `open` attribute, so a native dialog can be tested.
 */
export function installDialogPolyfill(): void {
  const proto = HTMLDialogElement.prototype as unknown as Record<string, unknown>
  // What a browser does around a modal dialog: remember what had focus, give it back when the dialog closes.
  const opener = new WeakMap<HTMLDialogElement, Element | null>()
  proto.showModal = function (this: HTMLDialogElement) {
    opener.set(this, document.activeElement)
    this.setAttribute('open', '')
    // Escape asks a modal dialog to close.
    this.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') this.close()
    })
  }
  proto.show = proto.showModal
  proto.close = function (this: HTMLDialogElement) {
    if (!this.hasAttribute('open')) return
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
    const back = opener.get(this)
    if (back instanceof HTMLElement && back.isConnected) back.focus()
  }
}

/** Answers the sign-out question with "sign out": the dialog that opened when the sign-out button was clicked. */
export async function confirmSignOut(user: { click: (element: Element) => Promise<void> }): Promise<void> {
  const dialog = screen.getByRole('dialog', { name: dict.vi.shell.signOutAsk.title })
  await user.click(within(dialog).getByRole('button', { name: dict.vi.shell.topBar.signOut }))
}

/** Strings of the page the reader can see or hear: text nodes and accessible names. */
export function everyString(root: ParentNode = document.body): string[] {
  const out: string[] = []
  const walker = document.createTreeWalker(root as Node, NodeFilter.SHOW_TEXT)
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const text = norm(n.textContent)
    if (text) out.push(text)
  }
  for (const el of (root as Element).querySelectorAll('[aria-label],[title],[placeholder],[alt]')) {
    for (const attr of ['aria-label', 'title', 'placeholder', 'alt']) {
      const v = el.getAttribute(attr)
      if (v) out.push(norm(v))
    }
  }
  return out
}
