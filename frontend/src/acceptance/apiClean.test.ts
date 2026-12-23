// API AC-12: no demonstration order or merchant identifier in product code.
// The sample identifiers live in the front end's own sample data and in the API's sample file only.
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'
import { describe, expect, it } from 'vitest'
import { fixtureMerchants, fixtureOrderDetails, fixtureUsers } from '../api/fixtures/data'

const FRONTEND = resolve(__dirname, '..', '..')
const SRC = join(FRONTEND, 'src')
const SAMPLE_FILE = join(FRONTEND, '..', 'backend', 'src', 'mra', 'api', 'sample_data.py')

function productFiles(): string[] {
  return (readdirSync(SRC, { recursive: true }) as string[])
    .map((f) => join(SRC, f))
    .filter((f) => /\.(ts|tsx|css)$/.test(f) && !/\.test\.(ts|tsx)$/.test(f))
    .filter((f) => {
      const rel = relative(SRC, f).split(sep)
      return rel[0] !== 'acceptance' && !(rel[0] === 'api' && rel[1] === 'fixtures') && rel[0] !== 'test-setup.ts'
    })
}

function frontEndSampleIds(): string[] {
  const ids = new Set<string>()
  for (const m of fixtureMerchants) {
    ids.add(m.merchantId)
    for (const o of fixtureOrderDetails(m.merchantId)) {
      for (const v of [o.orderId, o.contractId, o.capturePaymentId]) if (v) ids.add(v)
    }
  }
  for (const u of fixtureUsers) ids.add(u.userId)
  return [...ids].filter((v) => v.length >= 4)
}

function apiSampleIds(): string[] {
  const text = readFileSync(SAMPLE_FILE, 'utf8')
  return [...new Set([...text.matchAll(/"((?:DEMO)-[A-Z0-9-]+)"/g)].map((m) => m[1]!))]
}

describe('API AC-12 no sample identifier in product code', () => {
  it('API AC-12 the identifiers to look for are found (self-check)', () => {
    expect(frontEndSampleIds().length).toBeGreaterThan(10)
    expect(apiSampleIds().length).toBeGreaterThan(3)
  })

  it('API AC-12 no front-end sample id is written in a product file outside the sample data', () => {
    const ids = frontEndSampleIds()
    const hits = productFiles().flatMap((f) => {
      const text = readFileSync(f, 'utf8')
      return ids.filter((id) => text.includes(id)).map((id) => `${relative(FRONTEND, f)}: ${id}`)
    })
    expect(hits).toEqual([])
  })

  it('API AC-12 no API sample id is written in a product file of the front end', () => {
    const ids = apiSampleIds()
    const hits = productFiles().flatMap((f) => {
      const text = readFileSync(f, 'utf8')
      return ids.filter((id) => text.includes(id)).map((id) => `${relative(FRONTEND, f)}: ${id}`)
    })
    expect(hits).toEqual([])
  })

  it('API AC-12 no product file carries a sample-id shape', () => {
    const hits = productFiles().flatMap((f) => {
      const text = readFileSync(f, 'utf8')
      return /\b(FXT|DEMO)-[A-Z0-9-]+/.test(text) ? [relative(FRONTEND, f)] : []
    })
    expect(hits).toEqual([])
  })
})
