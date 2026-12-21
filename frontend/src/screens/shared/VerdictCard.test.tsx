import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ChannelVerdict } from '../../api/types'
import { LanguageProvider, type Language } from '../../i18n'
import { en } from '../../i18n/en'
import { vi as viDict } from '../../i18n/vi'
import { VerdictCard } from './VerdictCard'

const verdict = {
  channel: 'CH_TEST',
  provider: null,
  verdict: 'KEEP',
  rule: 'R1',
  summary: 'Test summary',
  evidence: [],
  vpbank: null,
  movedProviders: [],
  vpbankBlocks: [],
  providers: [
    {
      provider: 'PV_TEST',
      method: null,
      measures: null,
      providerSettledOrders: 4,
      providerLowVolume: false,
      attributableExceptions: 1,
      attributableOwedVnd: 12_000,
      counterpartyRisk: false,
      ordersPerPayout: null,
    },
  ],
} as unknown as ChannelVerdict

function renderIn(language: Language) {
  render(
    <LanguageProvider initialLanguage={language}>
      <VerdictCard verdict={verdict} />
    </LanguageProvider>,
  )
  // the providers sit in a closed fold until the reader opens it
  return screen.getByRole('table', { hidden: true })
}

describe('providers on the channel: the owed column says whose owed it is', () => {
  for (const [language, dict] of [['vi', viDict], ['en', en]] as const) {
    it(`${language}: the header names the provider as the cause and differs from the Measures header`, () => {
      const table = renderIn(language)
      const header = within(table).getAllByRole('columnheader', { hidden: true }).at(-1)!
      expect(header.textContent).toContain(dict.channels.advice.providers.columns.owed)
      expect(dict.channels.advice.providers.columns.owed).not.toBe(dict.channels.measures.columns.owed)
      expect(dict.channels.advice.providers.columns.owed.toLowerCase()).toMatch(language === 'vi' ? /nhà cung cấp/ : /provider/)
    })

    it(`${language}: a line under the title says what the column counts`, () => {
      renderIn(language)
      expect(screen.getByText(dict.channels.advice.providers.owedNote)).toBeInTheDocument()
    })
  }
})

// Added (demo wording): the card's title and move line name channels and providers, never their codes.
describe('a move verdict names the providers it moves', () => {
  const move = {
    ...verdict,
    channel: 'WEB',
    verdict: 'CHANGE_PROVIDER',
    alternativeProvider: 'VIETQR',
    movedProviders: ['JNT', 'BANK_TRANSFER'],
    providers: [],
  } as unknown as ChannelVerdict
  for (const [language, line] of [
    ['vi', 'Đổi J&T Express, Chuyển khoản sang VietQR'],
    ['en', 'Move J&T Express, Bank transfer to VietQR'],
  ] as const) {
    it(`${language}: the move line reads the names`, () => {
      const { container } = render(
        <LanguageProvider initialLanguage={language}>
          <VerdictCard verdict={move} />
        </LanguageProvider>,
      )
      const text = (container.textContent ?? '').replace(/\s+/g, ' ')
      expect(text).toContain(line)
      expect(text).toContain('Website')
      expect(text).not.toMatch(/\b(WEB|JNT|VIETQR|BANK_TRANSFER)\b/)
    })
  }
})

// Added (demo wording): a separate business account is not a collection method, so the card does not call it one.
describe('the separate business account card', () => {
  const separate = {
    ...verdict,
    channel: 'ALL',
    verdict: 'ADD',
    rule: 'ADD_SEPARATE_BUSINESS_ACCOUNT',
    addMethod: 'SEPARATE_BUSINESS_ACCOUNT',
    providers: [],
  } as unknown as ChannelVerdict
  for (const [language, dict] of [['vi', viDict], ['en', en]] as const) {
    it(`${language}: carries its own badge, no collection-method line and no channel code`, () => {
      const { container } = render(
        <LanguageProvider initialLanguage={language}>
          <VerdictCard verdict={separate} wholeBusiness />
        </LanguageProvider>,
      )
      const text = container.textContent ?? ''
      expect(text).toContain(dict.channels.advice.wholeBusiness)
      expect(text).toContain(dict.channels.advice.separateAccount)
      expect(text).not.toContain(dict.channels.advice.verdicts.ADD)
      expect(text).not.toContain(dict.channels.advice.addMethodLine.split('{')[0]!.trim())
      expect(text).not.toMatch(/\bALL\b/)
    })
  }
})
