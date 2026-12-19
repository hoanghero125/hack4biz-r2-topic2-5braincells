// UI AC-1 (tokens and font) and the clean-data guard for the demo screens.
// What only a browser can see (the computed font, row heights, no sideways scroll, axe) is in e2e/ui.spec.ts.
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'
import { describe, expect, it } from 'vitest'

const FRONTEND = resolve(__dirname, '..', '..')
const SRC = join(FRONTEND, 'src')
const css = readFileSync(join(SRC, 'index.css'), 'utf8')

/** The tokens of the design, section 1, with their hex values. */
const TOKENS: Record<string, string> = {
  page: '#EDF5E8',
  sheet: '#FFFFFF',
  band: '#F5F8EF',
  tint: '#EEF4E6',
  rule: '#D7DFD0',
  'rule-strong': '#7F9585',
  text: '#14201A',
  muted: '#5B6B61',
  brand: '#024A3F',
  accent: '#23784B',
  'accent-soft': '#E2EAB7',
  'accent-edge': '#78A376',
  'owed-bg': '#FBF0DE',
  'owed-text': '#82480E',
  'wait-bg': '#E7EFE3',
  'wait-text': '#2F5A3E',
  danger: '#B42318',
  'danger-bg': '#FDECEA',
  'g-matched': '#2F8757',
  'g-way': '#7D9A70',
  'g-action': '#C9812C',
  amber: '#F0A12E',
  'ok-bg': '#DCEFE1',
  'ok-text': '#1D5A38',
  'held-bg': '#E1E9F4',
  'held-text': '#234469',
  'flag-bg': '#CFD8D3',
}

function productFiles(): string[] {
  return (readdirSync(SRC, { recursive: true }) as string[])
    .map((f) => join(SRC, f))
    .filter((f) => /\.(ts|tsx|css)$/.test(f) && !/\.test\.(ts|tsx)$/.test(f))
    .filter((f) => relative(SRC, f).split(sep)[0] !== 'acceptance' && !relative(SRC, f).endsWith('api/schema.ts'))
}

describe('UI AC-1 tokens', () => {
  for (const [name, hex] of Object.entries(TOKENS)) {
    it(`UI AC-1 index.css defines --color-${name} as ${hex}`, () => {
      const found = new RegExp(`--color-${name}\\s*:\\s*(#[0-9a-fA-F]{6})\\s*;`).exec(css)
      expect(found, `--color-${name} is defined`).not.toBeNull()
      expect(found![1]!.toUpperCase()).toBe(hex)
    })
  }

  for (const old of ['ink', 'alert', 'assume', 'past']) {
    it(`UI AC-1 no --color-${old}* token is left in index.css`, () => {
      expect(css).not.toMatch(new RegExp(`--color-${old}(-|\\s*:)`))
    })
    it(`UI AC-1 no component still uses a ${old}* colour class`, () => {
      const users = productFiles()
        .filter((f) => /\.tsx?$/.test(f))
        .filter((f) => new RegExp(`\\b(bg|text|border|ring|fill|stroke|from|to|divide|outline|shadow)-${old}(-[a-z]+)?\\b`).test(readFileSync(f, 'utf8')))
        .map((f) => relative(FRONTEND, f))
      expect(users).toEqual([])
    })
  }
})

describe('UI AC-1 font', () => {
  it('UI AC-1 Inter-vi.woff2 and OFL.txt are in src/assets/fonts', () => {
    const dir = join(SRC, 'assets', 'fonts')
    expect(existsSync(join(dir, 'Inter-vi.woff2')), 'Inter-vi.woff2').toBe(true)
    expect(existsSync(join(dir, 'OFL.txt')), 'OFL.txt').toBe(true)
  })

  it('UI AC-1 the font file is a real woff2 of a sensible size', () => {
    const file = join(SRC, 'assets', 'fonts', 'Inter-vi.woff2')
    expect(existsSync(file)).toBe(true)
    expect(readFileSync(file).subarray(0, 4).toString('latin1')).toBe('wOF2')
    expect(statSync(file).size).toBeGreaterThan(20_000)
    expect(statSync(file).size).toBeLessThan(150_000)
  })

  it('UI AC-1 the license text is the SIL Open Font License', () => {
    const file = join(SRC, 'assets', 'fonts', 'OFL.txt')
    expect(existsSync(file)).toBe(true)
    expect(readFileSync(file, 'utf8')).toMatch(/SIL OPEN FONT LICENSE/i)
  })

  it('UI AC-1 index.css declares an Inter @font-face from the local file and puts Inter first', () => {
    expect(css).toMatch(/@font-face\s*{[^}]*font-family:\s*['"]?Inter['"]?/)
    expect(css).toMatch(/Inter-vi\.woff2/)
    expect(css).toMatch(/--font-sans\s*:\s*['"]?Inter['"]?\s*,/)
  })

  it('UI AC-1 nothing in the product or the page loads a font or a style from another origin', () => {
    const files = [...productFiles(), join(FRONTEND, 'index.html')]
    const hits = files.flatMap((f) => {
      const text = readFileSync(f, 'utf8')
      return [...text.matchAll(/(?:url\(\s*|href=|src=|@import\s+)['"]?(https?:)?\/\/[^\s'")]+/g)].map((m) => `${relative(FRONTEND, f)}: ${m[0]}`)
    })
    expect(hits).toEqual([])
  })
})

describe('UI clean: no organisers\' identifier in anything the product imports', () => {
  it('UI clean no order, merchant, shipment or payment id of the organisers\' data in product code or fixtures', () => {
    const hits = productFiles().flatMap((f) => {
      const text = readFileSync(f, 'utf8')
      return /\b(MCH|ORD|SHP|PAY|CTR|STL)-\d{2,}\b|\bDEMO-[A-Z]+-MCH/.test(text) ? [relative(FRONTEND, f)] : []
    })
    expect(hits).toEqual([])
  })
})
