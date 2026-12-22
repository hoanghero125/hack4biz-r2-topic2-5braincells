// The AI investigation tab shows a cited fact as a worked-out fact or as a record by what the API says
// (`isDerived`, `isNamedByField`, `subjectIds`), never by the shape of its key or the name of its table. Every id here is made up for these tests.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { investigationIdOf, openApp, type FakeReference, type World } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const page = () => norm(document.body.textContent)

const worked: FakeReference = {
  reference: 'W9.contractual_net_vnd',
  recordId: 'W9',
  table: 'computed_t',
  field: 'contractual_net_vnd',
  value: 300_000,
  valueType: 'vnd',
  labels: [],
  isDerived: true,
  isNamedByField: true,
  subjectIds: ['T-ORD-5', 'T-PAY-2'],
}
// Its key looks like a worked-out block, but the API says it is a loaded record.
const loaded: FakeReference = {
  reference: 'calc.T-REC-1.cap_bps',
  recordId: 'calc.T-REC-1',
  table: 'contracts',
  field: 'cap_bps',
  value: 9100,
  valueType: 'bps',
  labels: [],
  isDerived: false,
  isNamedByField: false,
  subjectIds: [],
}

// A ledger row: not derived, but its field has a dictionary name, so it reads in words as always.
const receivable: FakeReference = {
  reference: 'R1.invoice_ar_vnd',
  recordId: 'R1',
  table: 't',
  field: 'invoice_ar_vnd',
  value: 250_000,
  valueType: 'vnd',
  labels: [],
  isDerived: false,
  isNamedByField: true,
  subjectIds: ['T-ORD-7'],
}
// A loaded order whose field also has a dictionary name keeps the record line.
const orderRecord: FakeReference = {
  reference: 'T-ORD-8.customer_payable_vnd',
  recordId: 'T-ORD-8',
  table: 'orders',
  field: 'customer_payable_vnd',
  value: 90_000,
  valueType: 'vnd',
  labels: [],
  isDerived: false,
  isNamedByField: false,
  subjectIds: [],
}

// A cash day lists up to twenty orders besides the day itself.
const cashDay: FakeReference = {
  reference: 'D1.order_count',
  recordId: 'D1',
  table: 'computed_t',
  field: 'order_count',
  value: 20,
  valueType: 'int',
  labels: [],
  isDerived: true,
  isNamedByField: true,
  subjectIds: ['T-DAY', ...Array.from({ length: 20 }, (_, i) => `T-O-${i + 1}`)],
}

function world(): World {
  const w = buildCaseWorld()
  const inv = w.investigations[investigationIdOf(N.loss)]!
  inv.references = [...inv.references, worked, loaded, cashDay, receivable, orderRecord]
  inv.result!.hypotheses = [{ ...inv.result!.hypotheses[0]!, evidenceFor: [worked.reference, loaded.reference, cashDay.reference, receivable.reference, orderRecord.reference] }, ...inv.result!.hypotheses.slice(1)]
  return w
}

/** One entry per evidence row: its cells (record, field, value) joined by " | ". */
async function evidenceItems(): Promise<string[]> {
  await openApp({ path: casePath(N.loss, 'investigation'), signedInAs: OWNER_ID, world: world() })
  await screen.findByRole('heading', { level: 1, name: `Hồ sơ đơn ${code(N.loss)}` }, { timeout: 10_000 })
  await waitFor(() => expect(page()).toContain('Giả thuyết thử nghiệm một.'), { timeout: 4000 })
  const panel = await screen.findByRole('tabpanel')
  return within(panel)
    .getAllByRole('row')
    .map((row) => within(row).queryAllByRole('cell').map(textOf).join(' | '))
}

describe('investigation tab references', () => {
  it('a fact the API calls derived shows by its field name and the subjects the API names', async () => {
    const items = await evidenceItems()
    expect(items.some((text) => text.startsWith('T-ORD-5 · T-PAY-2 | Phải thu theo hợp đồng | '))).toBe(true)
    cleanup()
  })

  it('a record the API does not call derived shows as a record, whatever its key looks like', async () => {
    const items = await evidenceItems()
    expect(items.some((text) => text.startsWith('calc.T-REC-1 | ') && text.endsWith(' | 91%'))).toBe(true)
    cleanup()
  })

  it('a long list of subjects shows its first three and how many more', async () => {
    const items = await evidenceItems()
    const line = items.find((text) => text.includes('T-DAY'))
    expect(line).toBeDefined()
    expect(line).toContain('T-DAY · T-O-1 · T-O-2 +18 | ')
    expect(line).not.toContain('T-O-3')
    cleanup()
  })

  it('a ledger row not called derived still reads in words, with its order', async () => {
    const items = await evidenceItems()
    expect(items.some((text) => text.startsWith('T-ORD-7 | Phải thu theo hóa đơn | '))).toBe(true)
    cleanup()
  })

  it('a loaded record keeps the record line, and names its field in words when the dictionary has a name for it', async () => {
    const items = await evidenceItems()
    expect(items.some((text) => text.startsWith('T-ORD-8 | Khách phải trả | '))).toBe(true)
    expect(items.some((text) => text.includes('customer_payable_vnd'))).toBe(false)
    cleanup()
  })
})
