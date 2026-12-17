// API AC-1: the front end's API types are generated from docs/api/openapi.json and nothing repeats them by hand.
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, relative, resolve, sep } from 'node:path'
import { describe, expect, it } from 'vitest'

const FRONTEND = resolve(__dirname, '..', '..')
const ROOT = resolve(FRONTEND, '..')
const read = (path: string) => readFileSync(path, 'utf8')

interface Pkg {
  scripts: Record<string, string>
  dependencies?: Record<string, string>
  devDependencies?: Record<string, string>
}
const webPkg = JSON.parse(read(join(FRONTEND, 'package.json'))) as Pkg
const rootPkg = JSON.parse(read(join(ROOT, 'package.json'))) as Pkg

describe('API AC-1 generated types: the tool and the scripts', () => {
  it('API AC-1 openapi-typescript is a development dependency with an exact version', () => {
    expect(webPkg.devDependencies?.['openapi-typescript']).toMatch(/^\d+\.\d+\.\d+$/)
    expect(webPkg.dependencies?.['openapi-typescript']).toBeUndefined()
  })

  it('API AC-1 the installed openapi-typescript is the pinned version', () => {
    const file = join(FRONTEND, 'node_modules', 'openapi-typescript', 'package.json')
    expect(existsSync(file), 'openapi-typescript is installed in frontend/node_modules').toBe(true)
    expect((JSON.parse(read(file)) as { version: string }).version).toBe(webPkg.devDependencies?.['openapi-typescript'])
  })

  it('API AC-1 the front-end script gen:api runs openapi-typescript on the contract and writes src/api/schema.ts', () => {
    const script = webPkg.scripts['gen:api'] ?? ''
    const tokens = script.trim().split(/\s+/)
    expect(tokens[0]).toBe('openapi-typescript')
    expect(resolve(FRONTEND, tokens[1] ?? '')).toBe(join(ROOT, 'docs', 'api', 'openapi.json'))
    const out = tokens.findIndex((t) => t === '-o' || t === '--output')
    expect(out, 'an output flag').toBeGreaterThan(0)
    expect(resolve(FRONTEND, tokens[out + 1] ?? '')).toBe(join(FRONTEND, 'src', 'api', 'schema.ts'))
  })

  it('API AC-1 the root script gen:api writes the OpenAPI file first and then the front-end types', () => {
    const script = rootPkg.scripts['gen:api'] ?? ''
    const steps = script.split(' && ').map((s) => s.trim())
    expect(steps).toHaveLength(2)
    expect(steps[0]).toMatch(/mra openapi\s+--out\s+docs\/api\/openapi\.json$/)
    expect(steps[1]).toMatch(/^npm --prefix frontend run gen:api$/)
    expect(script).not.toMatch(/\|\||;/)
  })
})

describe('API AC-1 the committed types are what the contract generates', () => {
  // Slow because it starts the generator as a child process: 0.6 s alone, over 2 s when the machine is busy.
  it('API AC-1 running the generator on docs/api/openapi.json gives exactly the committed src/api/schema.ts', () => {
    const committedPath = join(FRONTEND, 'src', 'api', 'schema.ts')
    expect(existsSync(committedPath), 'frontend/src/api/schema.ts is committed').toBe(true)
    const bin = join(FRONTEND, 'node_modules', '.bin', 'openapi-typescript')
    expect(existsSync(bin), 'the generator is installed').toBe(true)

    // Run the script's own command, with only the output moved to a temporary folder.
    const tokens = (webPkg.scripts['gen:api'] ?? '').trim().split(/\s+/)
    const out = tokens.findIndex((t) => t === '-o' || t === '--output')
    expect(out).toBeGreaterThan(0)
    const dir = mkdtempSync(join(tmpdir(), 'api-types-'))
    try {
      const target = join(dir, 'schema.ts')
      const args = tokens.slice(1)
      args[out] = target
      execFileSync(bin, args, { cwd: FRONTEND, stdio: 'pipe', timeout: 60_000 })
      expect(read(target)).toBe(read(committedPath))
    } finally {
      rmSync(join(dir, 'schema.ts'), { force: true })
      rmSync(dir, { recursive: true, force: true })
    }
  }, 65_000)

  it('API AC-1 the committed types describe the orders route with the contract\'s sort values', () => {
    const text = read(join(FRONTEND, 'src', 'api', 'schema.ts'))
    expect(text).toContain('"/api/merchants/{merchantId}/orders"')
    expect(text).toMatch(/"orderTime" \| "expectedPayoutDate" \| "contractualNetVnd" \| "exposureVnd"/)
    expect(text).toMatch(/"ASC" \| "DESC"/)
  })
})

function productFiles(): string[] {
  const root = join(FRONTEND, 'src')
  return (readdirSync(root, { recursive: true }) as string[])
    .map((f) => join(root, f))
    .filter((f) => /\.(ts|tsx)$/.test(f) && !/\.test\.(ts|tsx)$/.test(f))
    .filter((f) => {
      const rel = relative(root, f).split(sep)
      return rel[0] !== 'acceptance' && f !== join(root, 'api', 'schema.ts') && f !== join(root, 'test-setup.ts')
    })
}

describe('API AC-1 no hand-written copy of the contract', () => {
  it('API AC-1 types.ts, if it remains, only re-exports or aliases names from ./schema', () => {
    const file = join(FRONTEND, 'src', 'api', 'types.ts')
    if (!existsSync(file)) return
    const text = read(file)
    expect(text).not.toMatch(/\binterface\s+\w+/)
    expect(text).not.toMatch(/\btype\s+\w+(<[^>]*>)?\s*=\s*\{/)
    expect(text).toMatch(/from ['"]\.\/schema['"]/)
  })

  it('API AC-1 no product file declares a contract shape as an interface or an object type', () => {
    const names = '(OrderSummary|OrderDetail|Meta|DemoUser|SessionUser|MerchantRef|Merchant|Pagination|FeeBreakdown|ErrorBody|OrdersQuery)'
    const hits = productFiles().flatMap((f) => {
      const text = read(f)
      const found = [
        ...text.matchAll(new RegExp(`\\binterface\\s+${names}\\b`, 'g')),
        ...text.matchAll(new RegExp(`\\btype\\s+${names}(<[^>]*>)?\\s*=\\s*\\{`, 'g')),
      ]
      return found.map((m) => `${relative(FRONTEND, f)}: ${m[0]}`)
    })
    expect(hits).toEqual([])
  })

  it('API AC-1 the client and the screens take their types from the generated file (directly or through types.ts)', () => {
    const client = read(join(FRONTEND, 'src', 'api', 'client.ts'))
    expect(client).toMatch(/from ['"]\.\/(schema|types)['"]/)
    const orders = read(join(FRONTEND, 'src', 'screens', 'Orders.tsx'))
    expect(orders).toMatch(/from ['"]\.\.\/api\/(schema|types)['"]/)
  })

  it('API AC-1 no product file still uses a name the old hand-written types had and the contract does not', () => {
    const stale = ['primaryCause', 'baseDayMovedFor', 'merchantIds']
    const hits = productFiles().flatMap((f) => {
      const text = read(f)
      return stale.filter((s) => text.includes(s)).map((s) => `${relative(FRONTEND, f)}: ${s}`)
    })
    expect(hits).toEqual([])
  })

  it('API AC-3 the screens read the root cause under the contract\'s name, rootCause', () => {
    const used = productFiles().some((f) => /\brootCause\b/.test(read(f)) && !f.endsWith(join('api', 'schema.ts')))
    expect(used, 'a product file reads rootCause').toBe(true)
  })

  it('API AC-3 no product file sends a lower-case sort order or the old default sort', () => {
    const hits = productFiles().flatMap((f) => {
      const text = read(f)
      const found: string[] = []
      if (/sortBy:\s*['"](orderId|channel|provider)['"]/.test(text)) found.push('old sortBy value')
      if (/sortOrder:\s*['"](asc|desc)['"]/.test(text)) found.push('lower-case sortOrder')
      return found.map((s) => `${relative(FRONTEND, f)}: ${s}`)
    })
    expect(hits).toEqual([])
  })
})
