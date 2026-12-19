// Both palettes live in index.css as tokens. Components must use the tokens, so one switch changes the whole page.
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = resolve(__dirname)
const css = readFileSync(join(SRC, 'index.css'), 'utf8')

/** Files that may name a raw colour: the browser-bar colours the theme code sets on the page. */
const ALLOWED_RAW_COLOUR = ['appearance.ts']

function productFiles(): string[] {
  return (readdirSync(SRC, { recursive: true }) as string[])
    .filter((f) => /\.(ts|tsx)$/.test(f) && !/\.test\.(ts|tsx)$/.test(f))
    .filter((f) => f.split(sep)[0] !== 'acceptance' && !f.endsWith(`api${sep}schema.ts`) && !f.includes(`fixtures${sep}`))
    .map((f) => join(SRC, f))
}

/** The `--color-*: value;` lines of the first block that starts with `selector`. */
function palette(selectorStart: string): Record<string, string> {
  const start = css.indexOf(selectorStart)
  expect(start, selectorStart).toBeGreaterThanOrEqual(0)
  const body = css.slice(css.indexOf('{', start) + 1, css.indexOf('}', start))
  return Object.fromEntries([...body.matchAll(/--color-([a-z-]+):\s*([^;]+);/g)].map((m) => [m[1]!, m[2]!.trim()]))
}

const light = palette('@theme {')
const dark = palette(":root[data-theme='dark']")
const previewLight = palette("[data-preview='light']")
const COLOUR_TOKENS = Object.keys(dark)

describe('no raw colour in components', () => {
  it('has no hex, rgb or hsl colour outside the token file', () => {
    const offenders = productFiles()
      .filter((f) => !ALLOWED_RAW_COLOUR.includes(relative(SRC, f)))
      .filter((f) => /#[0-9a-fA-F]{3,8}\b|\b(rgb|hsl)a?\(/.test(readFileSync(f, 'utf8')))
      .map((f) => relative(SRC, f))
    expect(offenders).toEqual([])
  })

  it('has no colour in index.css outside the three token blocks (hex, rgb, hsl, oklch, color-mix, named colours)', () => {
    // The blocks that hold the values: @theme, the dark palette, and the palette of the light preview card.
    const outside = css
      .replace(/@theme\s*\{[^}]*\}/, '')
      .replace(/:root\[data-theme='dark'\],\s*\[data-preview='dark'\]\s*\{[^}]*\}/, '')
      .replace(/\[data-preview='light'\]\s*\{[^}]*\}/, '')
      .replace(/\/\*[\s\S]*?\*\//g, '')
    const functions = outside.match(/#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch|color-mix|color)\(/g) ?? []
    const named = 'white|black|red|green|blue|gray|grey|silver|maroon|purple|fuchsia|lime|olive|yellow|navy|teal|aqua|orange|pink|brown|gold|ivory|beige|tan|coral|salmon|khaki|crimson|indigo|violet|plum|orchid|azure|cyan|magenta'
    const declarations = [...outside.matchAll(/(?:^|[;{\s])((?:[a-z-]*color|background|border[a-z-]*|outline[a-z-]*|fill|stroke|box-shadow|text-shadow|text-decoration)\s*:\s*[^;}]*)/g)].map((m) => m[1]!)
    const namedHits = declarations.filter((d) => new RegExp(`(^|[\\s:,(])(?:${named})(?=[\\s;,)]|$)`, 'i').test(d.replace(/var\([^)]*\)/g, '')))
    expect([...functions, ...namedHits]).toEqual([])
  })

  it('uses no colour from the stock palette: white, black, slate, red and so on', () => {
    const stock = /\b(?:bg|text|border|ring|fill|stroke|from|to|via|divide|outline|decoration|shadow)-(?:white|black|(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|pink|rose)-\d)/
    const offenders = productFiles()
      .filter((f) => stock.test(readFileSync(f, 'utf8')))
      .map((f) => relative(SRC, f))
    expect(offenders).toEqual([])
  })

  it('sizes text in rem so the text-size setting reaches it', () => {
    const offenders = productFiles()
      .filter((f) => /\b(?:text|leading)-\[\d+(?:\.\d+)?px\]/.test(readFileSync(f, 'utf8')))
      .map((f) => relative(SRC, f))
    expect(offenders).toEqual([])
  })
})

describe('the two palettes', () => {
  it('give the dark theme a value for every colour token of the light theme', () => {
    const lightTokens = Object.keys(light).filter((k) => !k.startsWith('radius'))
    expect(COLOUR_TOKENS.sort()).toEqual(lightTokens.sort())
  })

  it('give the light preview card the same values as the light theme', () => {
    expect(previewLight).toEqual(Object.fromEntries(COLOUR_TOKENS.map((k) => [k, light[k]])))
  })

  it('differ: dark is not the light palette', () => {
    for (const k of ['page', 'sheet', 'text', 'muted', 'brand', 'rule']) expect(dark[k], k).not.toBe(light[k])
  })
})

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
}
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi! + 0.05) / (lo! + 0.05)
}

/** Text pairs (4.5:1) and the borders and chart colours that carry meaning (3:1). */
const TEXT_PAIRS: [string, string][] = [
  ['text', 'page'], ['text', 'sheet'], ['text', 'band'], ['text', 'tint'], ['text', 'accent-soft'], ['text', 'flag-bg'],
  ['muted', 'page'], ['muted', 'sheet'], ['muted', 'band'], ['muted', 'tint'],
  ['brand', 'sheet'], ['brand', 'page'], ['brand', 'accent-soft'], ['brand', 'tint'],
  ['accent', 'sheet'], ['accent', 'page'], ['accent', 'tint'],
  ['on-brand', 'brand'], ['on-brand', 'accent'],
  ['owed-text', 'owed-bg'], ['owed-text', 'sheet'], ['wait-text', 'wait-bg'], ['ok-text', 'ok-bg'], ['held-text', 'held-bg'],
  ['danger', 'sheet'], ['danger', 'page'], ['danger', 'danger-bg'],
]
const NON_TEXT_PAIRS: [string, string][] = [
  ['rule-strong', 'sheet'], ['rule-strong', 'page'], ['rule-strong', 'band'],
  ['accent-edge', 'sheet'], ['accent-edge', 'accent-soft'],
  ['g-matched', 'sheet'], ['g-way', 'sheet'], ['g-action', 'sheet'], ['accent', 'sheet'],
]

for (const [name, palette_] of [['light', light], ['dark', dark]] as const) {
  describe(`contrast in the ${name} theme`, () => {
    for (const [fg, bg] of TEXT_PAIRS) {
      it(`${fg} on ${bg} is at least 4.5:1`, () => {
        expect(contrast(palette_[fg]!, palette_[bg]!)).toBeGreaterThanOrEqual(4.5)
      })
    }
    for (const [fg, bg] of NON_TEXT_PAIRS) {
      it(`${fg} against ${bg} is at least 3:1`, () => {
        expect(contrast(palette_[fg]!, palette_[bg]!)).toBeGreaterThanOrEqual(3)
      })
    }
  })
}
