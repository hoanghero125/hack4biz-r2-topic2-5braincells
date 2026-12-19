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
