// The English screens carry no Vietnamese text and no raw code where the interface has a label.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import type { Finding, RootCause } from '../api/types'
import { fixtureOrderDetails, fixtureRootCauses } from '../api/fixtures/data'
import { fixtureFindings } from '../api/fixtures/overviewData'
import { LanguageProvider, dictionaries } from '../i18n'
import { WorkTable } from '../screens/shared/WorkTable'
import { ACCOUNTANT, M1, ORDERS_PATH, findPanel, ordersTable, rowOf, setup, type Call } from './harness'
import { openApp } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath } from './test/caseWorld'
import { installDialogPolyfill, norm } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const en = dictionaries.en
const VIETNAMESE = /[àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]/i

const CODES = [
  'IN_TRANSIT', 'FEE_NOT_ACCRUED', 'FEE_OVERCHARGE', 'STALE_FEE_SCHEDULE', 'SETTLEMENT_LATE', 'REFUND_NOT_SYNCED',
  'COD_NOT_REMITTED', 'TRANSFER_UNMATCHED', 'DUPLICATE_CAPTURE', 'PARTIAL_PAYMENT', 'PLATFORM_SUBSIDY_MISSING',
  'COMMISSION_NOT_ACCRUED', 'PROVIDER_HOLD', 'SHIPPING_OMITTED', 'CHARGEBACK', 'CANCEL_NOT_REFUNDED',
  'ORDER_MAPPING_ERROR', 'FALSE_PAYMENT_SUCCESS', 'CASH_DRAWER_SHORT', 'WITHHOLDING_NOT_ACCRUED', 'PAYOUT_NETTING', 'NONE',
  // the causes of records that belong to no order (bank lines)
  'BANK_INTEREST', 'BANK_FEE',
]

/** The catalogue as the real API gives it today: Vietnamese names and no English ones. */
const catalogue = (): RootCause[] => fixtureRootCauses.map((c) => ({ ...c, nameEn: null }))
const catalogueWithoutEnglish = async (): Promise<Response> => Response.json({ data: catalogue() })
const intercept = (call: Call) => (call.path === '/api/reference/root-causes' ? catalogueWithoutEnglish() : undefined)

describe('the dictionaries name every root cause and every checker rule', () => {
  it('has an English and a Vietnamese label for each root cause code', () => {
    for (const code of CODES) {
      expect(en.common.rootCauses[code], code).toBeTruthy()
      expect(dictionaries.vi.common.rootCauses[code], code).toBeTruthy()
      expect(en.common.rootCauses[code]).not.toMatch(VIETNAMESE)
    }
  })

  it('has a name for each of C1 to C11 in both languages', () => {
    for (let i = 1; i <= 11; i += 1) {
      expect(en.caseFile.investigation.checkNames[`C${i}`], `C${i}`).toBeTruthy()
      expect(dictionaries.vi.caseFile.investigation.checkNames[`C${i}`], `C${i}`).toBeTruthy()
    }
  })
})

describe('English screens, with a catalogue that has no English names', () => {
  it('the order panel shows the cause in English', async () => {
    const withCause = fixtureOrderDetails(M1).find((o) => o.rootCause === 'SETTLEMENT_LATE' && o.differenceType !== 'NONE')
    expect(withCause, 'a fixture order with a cause').toBeDefined()
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, language: 'en', intercept })
    const table = await ordersTable()
    await h.user.click(within(rowOf(table, withCause!.orderId)).getAllByRole('cell')[1]!)
    const panel = await findPanel('en')
    await waitFor(() => expect(panel.textContent).toContain(en.common.rootCauses.SETTLEMENT_LATE))
    expect(norm(panel.textContent)).not.toMatch(VIETNAMESE)
  })

  it('the panel of a matched order shows its cause in English, never the code NONE', async () => {
    const matched = fixtureOrderDetails(M1).find((o) => o.rootCause === 'NONE')
    expect(matched, 'a fixture order that matches').toBeDefined()
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, language: 'en', intercept })
    const table = await ordersTable()
    await h.user.click(within(rowOf(table, matched!.orderId)).getAllByRole('cell')[1]!)
    const panel = await findPanel('en')
    await waitFor(() => expect(panel.textContent).toContain(en.common.rootCauses.NONE!))
    expect(norm(panel.textContent)).not.toMatch(VIETNAMESE)
    expect(norm(panel.textContent)).not.toMatch(/\bNONE\b/)
  })

  it('the to-do list shows causes in words, not codes', async () => {
    const rows: Finding[] = fixtureFindings(M1).slice(0, 3).map((f, i) => ({ ...f, rootCause: CODES[i]! }))
    const causes = catalogue()
    render(
      <LanguageProvider initialLanguage="en">
        <MemoryRouter>
          <WorkTable merchantId={M1} rows={rows} proposals={[]} causes={causes} lang="en" />
        </MemoryRouter>
      </LanguageProvider>,
    )
    const text = norm(screen.getByRole('table').textContent)
    expect(text).not.toMatch(/\b[A-Z]{2,}(_[A-Z]+)+\b/)
    expect(text).not.toMatch(VIETNAMESE)
    for (const code of CODES.slice(0, 3)) expect(text).toContain(en.common.rootCauses[code])
  })
})

describe('English case file', () => {
  it('each check says what it is, next to its code', async () => {
    await openApp({ path: casePath(N.loss, 'investigation'), signedInAs: OWNER_ID, world: buildCaseWorld(), language: 'en' })
    await screen.findByRole('heading', { level: 1 }, { timeout: 5000 })
    const panel = await screen.findByRole('tabpanel')
    await waitFor(() => expect(within(panel).getAllByText('C1', { exact: true })).not.toHaveLength(0), { timeout: 5000 })
    const row = within(panel).getAllByText('C1', { exact: true })[0]!.closest('li')!
    expect(norm(row.textContent)).toContain(en.caseFile.investigation.checkNames.C1)
  })
})

describe('every field the agent may cite has a label', () => {
  // The field names are read from the tools that build the evidence, so a new field without a label fails here.
  const source = readFileSync(join(__dirname, '..', '..', '..', 'backend', 'src', 'mra', 'agent', 'tools.py'), 'utf8')
  const fields = new Set([...source.matchAll(/"([a-z][a-z0-9_]*)":\s*\(/g)].map((m) => m[1]!))
  // The three deduction kinds each give a booked, an on-payout and a difference field.
  for (const kind of ['payment_fee', 'commission', 'withholding']) for (const part of ['booked_vnd', 'on_payout_vnd', 'difference_vnd']) fields.add(`${kind}_${part}`)
  // Ids stay as ids: a label would add nothing to "order_id", "payment_id" and the like.
  const IDS = new Set(['contract_id', 'journal_id', 'line_id', 'order_id', 'other_order_id', 'payment_id', 'refund_id', 'settlement_id', 'shipment_id', 'statement_line_id', 'tied_order_id'])

  it('finds the field list', () => {
    expect(fields.size).toBeGreaterThan(100)
  })

  for (const lang of ['en', 'vi'] as const) {
    it(`has a ${lang} label for each field that is not an id`, () => {
      const names = dictionaries[lang].caseFile.investigation.derivedFields as Record<string, string>
      const missing = [...fields].filter((f) => !IDS.has(f) && !names[f])
      expect(missing).toEqual([])
    })
  }

  it('English labels carry no Vietnamese', () => {
    for (const [field, label] of Object.entries(en.caseFile.investigation.derivedFields)) expect(label, field).not.toMatch(VIETNAMESE)
  })
})
