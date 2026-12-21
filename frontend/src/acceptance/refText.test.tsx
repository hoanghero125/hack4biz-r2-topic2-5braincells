// The sentences the API sends carry `{{reference}}` markers. A text that has a marker opened and never closed
// must show as it is, and must not make the screen wait.
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { LanguageProvider } from '../i18n'
import { RefText } from '../screens/case/RefText'
import type { InvestigationReference } from '../api/types'

const REFERENCES: InvestigationReference[] = [
  { reference: 'T-ORD-1.amount', recordId: 'T-ORD-1', table: 't', field: 'amount', value: 123_000, valueType: 'vnd', labels: [], isDerived: false, isNamedByField: false, subjectIds: [] },
]

function show(text: string) {
  const start = performance.now()
  const view = render(
    <LanguageProvider>
      <p data-testid="out">
        <RefText text={text} references={REFERENCES} />
      </p>
    </LanguageProvider>,
  )
  const took = performance.now() - start
  const shown = view.getByTestId('out').textContent ?? ''
  view.unmount()
  return { shown, took }
}

describe('RefText', () => {
  it('a long text with a marker opened and never closed, then many spaces, renders within 200 ms and is shown as it is', () => {
    const text = `Mở đầu {{${' '.repeat(4000)}`
    expect(text.length).toBeGreaterThanOrEqual(4000)
    const { shown, took } = show(text)
    expect(took).toBeLessThan(200)
    expect(shown).toBe(text)
  })

  it('a long text of opened markers with spaces between them renders within 200 ms and is shown as it is', () => {
    const text = '{{ '.repeat(1400)
    const { shown, took } = show(text)
    expect(took).toBeLessThan(200)
    expect(shown).toBe(text)
  })

  it('a marker that is closed is still replaced by the value, with or without spaces inside', () => {
    expect(show('Số tiền {{T-ORD-1.amount}} đã về').shown).toContain('123.000')
    expect(show('Số tiền {{ T-ORD-1.amount }} đã về').shown).toContain('123.000')
    expect(show('Số tiền {{T-ORD-1.amount}} đã về').shown).not.toContain('{{')
  })

  it('a marker the investigation does not list shows a dash, not the marker', () => {
    const { shown } = show('Giá trị {{T-ORD-9.unknown}} ở đây')
    expect(shown).not.toContain('{{')
  })

  describe('the sign of a negative amount', () => {
    const refs: InvestigationReference[] = [
      { reference: 'finding.exposure_vnd', recordId: null, table: null, field: 'exposure_vnd', value: -922_807, valueType: 'vnd', labels: [], isDerived: true, isNamedByField: true, subjectIds: [] },
    ]
    const shownIn = (lang: 'vi' | 'en', text: string) => {
      localStorage.setItem('revia.language', lang)
      const view = render(
        <LanguageProvider>
          <p data-testid="out">
            <RefText text={text} references={refs} />
          </p>
        </LanguageProvider>,
      )
      const out = view.getByTestId('out').textContent ?? ''
      view.unmount()
      localStorage.removeItem('revia.language')
      return out
    }

    it.each([
      ['vi', 'khoản thừa'],
      ['vi', 'ngày đó thiếu'],
      ['vi', 'bị trừ'],
      ['vi', 'hoa hồng sàn'],
      ['vi', 'phí cổng'],
      ['vi', 'ngân hàng ghi nợ'],
      ['vi', 'báo nợ ngân hàng'],
      ['vi', 'khoản hoàn'],
      ['vi', 'Phần thiếu quỹ tiền mặt ngày {{x}} là'],
      ['vi', 'Thiếu hụt quỹ tiền mặt ngày {{x}} là'],
      ['en', 'the extra excess'],
      ['en', 'an excess net of'],
      ['en', 'a shortfall of'],
      ['en', 'the penalty line of'],
      ['en', 'the drawer is short by'],
      ['en', 'the bank debited'],
      ['en', 'is below the expected cash by'],
    ] as const)('is dropped after words that already say which way the money went (%s: %s)', (lang, words) => {
      expect(shownIn(lang, `${words} {{finding.exposure_vnd}}.`)).toMatch(/ 922\.807\s₫\.$/)
    })

    it.each([
      ['vi', 'Chênh lệch là'],
      ['vi', 'tiền thực nhận của đơn là'],
      ['vi', 'số tiền thực giữ được là'],
      ['en', 'a variance of'],
      ['en', 'the money received for the order is'],
      ['en', 'a difference of'],
    ] as const)('stays where it carries meaning (%s: %s)', (lang, words) => {
      expect(shownIn(lang, `${words} {{finding.exposure_vnd}}.`)).toContain('-922.807')
    })
  })

  it('a provider code a text cites is shown by its name', () => {
    const refs: InvestigationReference[] = [
      { reference: 'SHP-1.carrier', recordId: 'SHP-1', table: 'shipments', field: 'carrier', value: 'JNT', valueType: 'code', labels: [], isDerived: false, isNamedByField: false, subjectIds: [] },
    ]
    const view = render(
      <LanguageProvider>
        <p data-testid="out">
          <RefText text="hãng {{SHP-1.carrier}}" references={refs} />
        </p>
      </LanguageProvider>,
    )
    expect(view.getByTestId('out').textContent).toBe('hãng J&T Express')
  })

  it('a bank line kind is shown by its name, not its code', () => {
    const refs: InvestigationReference[] = [
      { reference: 'BNK-1.kind', recordId: 'BNK-1', table: 'bank_lines', field: 'kind', value: 'CUSTOMER_TRANSFER', valueType: 'code', labels: [], isDerived: false, isNamedByField: false, subjectIds: [] },
    ]
    const view = render(
      <LanguageProvider>
        <p data-testid="out">
          <RefText text="{{BNK-1.kind}}" references={refs} />
        </p>
      </LanguageProvider>,
    )
    expect(view.getByTestId('out').textContent).toBe('Chuyển khoản của khách')
  })
})
