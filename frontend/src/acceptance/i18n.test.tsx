import { screen, waitFor } from '@testing-library/react'
import { readFileSync, readdirSync } from 'node:fs'
import { join, relative, sep } from 'node:path'
import ts from 'typescript'
import { describe, expect, it } from 'vitest'
import { FIXTURE_IDS } from '../api/fixtures/data'
import { dictionaries } from '../i18n'
import { ACCOUNTANT, ORDERS_PATH, dict, findPanel, interpolate, opener, ordersTable, setup, switchLanguage } from './harness'

// ---------------------------------------------------------------- AC-5 (a) the two dictionaries have the same keys

type Tree = { [key: string]: Tree | string }

export function leafPaths(value: unknown, prefix = ''): string[] {
  if (typeof value !== 'object' || value === null) return [prefix]
  return Object.entries(value).flatMap(([k, v]) => leafPaths(v, prefix ? `${prefix}.${k}` : k))
}

/** Keys present in one dictionary and not the other. */
export function keyDifference(a: unknown, b: unknown) {
  const pa = new Set(leafPaths(a))
  const pb = new Set(leafPaths(b))
  return {
    onlyInFirst: [...pa].filter((p) => !pb.has(p)).sort(),
    onlyInSecond: [...pb].filter((p) => !pa.has(p)).sort(),
  }
}

describe('AC-5 dictionaries', () => {
  it('AC-5 Vietnamese and English have exactly the same keys', () => {
    const diff = keyDifference(dictionaries.vi, dictionaries.en)
    expect(diff, 'keys that exist in only one language').toEqual({ onlyInFirst: [], onlyInSecond: [] })
  })

  it('AC-5 the key comparison does notice a key deleted from one side', () => {
    const copy = structuredClone(dictionaries.en) as unknown as Tree
    const orders = copy.orders as Tree
    delete orders.title
    expect(keyDifference(dictionaries.vi, copy)).toEqual({ onlyInFirst: ['orders.title'], onlyInSecond: [] })
    const nested = structuredClone(dictionaries.vi) as unknown as Tree
    delete ((nested.common as Tree).errors as Tree).NOT_FOUND
    expect(keyDifference(nested, dictionaries.en).onlyInSecond).toEqual(['common.errors.NOT_FOUND'])
  })
})

// ---------------------------------------------------------------- AC-5 (b) switching to English changes every visible string

function entries(value: unknown, prefix = ''): [string, string][] {
  if (typeof value === 'string') return [[prefix, value]]
  if (typeof value !== 'object' || value === null) return []
  return Object.entries(value).flatMap(([k, v]) => entries(v, prefix ? `${prefix}.${k}` : k))
}
const enByPath = new Map(entries(dictionaries.en))
const enValues = [...enByPath.values()]

/** Vietnamese strings that differ from their English twin, as patterns (placeholders match anything). */
const vietnameseOnly: { path: string; text: string; pattern: RegExp }[] = entries(dictionaries.vi)
  .filter(([path, text]) => text.length >= 4 && enByPath.get(path) !== text && !enValues.some((e) => e.includes(text)))
  .map(([path, text]) => ({
    path,
    text,
    pattern: new RegExp(
      text
        .split(/\{\w+\}/)
        .map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
        .join('[\\s\\S]*?'),
    ),
  }))

function visibleStrings(): string[] {
  const out: string[] = []
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const parent = (n as Text).parentElement
    if (!parent || ['SCRIPT', 'STYLE'].includes(parent.tagName)) continue
    const text = (n.textContent ?? '').trim()
    if (text) out.push(text)
  }
  for (const el of document.body.querySelectorAll('[aria-label],[title],[placeholder],[alt]')) {
    for (const attr of ['aria-label', 'title', 'placeholder', 'alt']) {
      const v = el.getAttribute(attr)
      if (v) out.push(v)
    }
  }
  return out
}

function leftovers(): string[] {
  const seen = visibleStrings()
  return vietnameseOnly
    .filter(({ pattern }) => seen.some((s) => pattern.test(s)))
    .map(({ path, text }) => `${path}: ${text}`)
}

describe('AC-5 two languages', () => {
  it('AC-5 Vietnamese is the default language', async () => {
    await setup({ path: '/sign-in' })
    expect(await screen.findByRole('heading', { name: dict.vi.signIn.title })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('vi')
  })

  it('AC-5 the language switch changes the sign-in screen to English, with no Vietnamese string left', async () => {
    const h = await setup({ path: '/sign-in' })
    await screen.findByRole('heading', { name: dict.vi.signIn.title })
    await switchLanguage(h, 'en')
    expect(await screen.findByRole('heading', { name: dict.en.signIn.title })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
    expect(leftovers()).toEqual([])
  })

  it('AC-5 the shell and the Orders screen are fully English after the switch', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await switchLanguage(h, 'en')
    expect(await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: dict.en.orders.title })).toBeInTheDocument()
    await waitFor(() => expect(leftovers()).toEqual([]))
  })

  it('AC-5 the order panel is fully English after the switch', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await switchLanguage(h, 'en')
    await screen.findByRole('heading', { name: dict.en.orders.title })
    await h.user.click(opener(screen.getByRole('table'), FIXTURE_IDS.movedForBothOrderId, 'en'))
    const panel = await findPanel('en')
    expect(panel.textContent).toContain(interpolate(dict.en.orders.detail.movedForCutoff, { hour: 17 }))
    expect(panel.textContent).toContain(dict.en.orders.detail.movedForNonBusinessDay)
    await waitFor(() => expect(leftovers()).toEqual([]))
  })

  it('AC-5 the not-available page is fully English after the switch', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await switchLanguage(h, 'en')
    const nav = await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })
    const label = nav.querySelectorAll('*')
    const target = [...label].find((e) => e.children.length === 0 && e.textContent === dict.en.shell.nav.matching)
    expect(target, 'the Matching group in English').toBeDefined()
    await h.user.click(target as HTMLElement)
    expect(await screen.findByRole('heading', { name: dict.en.notAvailable.title })).toBeInTheDocument()
    expect(leftovers()).toEqual([])
  })

  it('AC-5 switching back returns the screen to Vietnamese', async () => {
    const h = await setup({ path: '/sign-in' })
    await screen.findByRole('heading', { name: dict.vi.signIn.title })
    await switchLanguage(h, 'en')
    await screen.findByRole('heading', { name: dict.en.signIn.title })
    await switchLanguage(h, 'vi', 'en')
    expect(await screen.findByRole('heading', { name: dict.vi.signIn.title })).toBeInTheDocument()
  })

  it('AC-5 the scan for leftovers can see a Vietnamese string (guards against a vacuous pass)', async () => {
    await setup({ path: '/sign-in' })
    await screen.findByRole('heading', { name: dict.vi.signIn.title })
    expect(leftovers().length).toBeGreaterThan(5)
  })
})

// ---------------------------------------------------------------- AC-5 (c) no hard-coded user-facing string in a component

const TEXT_ATTRIBUTES = new Set([
  'aria-label',
  'aria-description',
  'aria-placeholder',
  'aria-roledescription',
  'aria-valuetext',
  'title',
  'placeholder',
  'alt',
  'label',
])
const hasLetters = (s: string) => /\p{L}/u.test(s)

function literalsIn(node: ts.Node | undefined): string[] {
  if (!node) return []
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return [node.text]
  if (ts.isTemplateExpression(node)) return [node.head.text, ...node.templateSpans.map((s) => s.literal.text)]
  if (ts.isParenthesizedExpression(node)) return literalsIn(node.expression)
  if (ts.isConditionalExpression(node)) return [...literalsIn(node.whenTrue), ...literalsIn(node.whenFalse)]
  if (ts.isBinaryExpression(node)) {
    const op = node.operatorToken.kind
    if (
      op === ts.SyntaxKind.AmpersandAmpersandToken ||
      op === ts.SyntaxKind.BarBarToken ||
      op === ts.SyntaxKind.QuestionQuestionToken
    ) {
      return [...literalsIn(node.left), ...literalsIn(node.right)]
    }
  }
  return []
}

export function hardCodedStrings(source: string, fileName = 'x.tsx'): string[] {
  const file = ts.createSourceFile(fileName, source, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TSX)
  const found: string[] = []
  const visit = (node: ts.Node) => {
    if (ts.isJsxText(node) && hasLetters(node.text)) found.push(`text: ${node.text.trim()}`)
    if (ts.isJsxExpression(node) && node.parent && (ts.isJsxElement(node.parent) || ts.isJsxFragment(node.parent))) {
      for (const s of literalsIn(node.expression)) if (hasLetters(s)) found.push(`child expression: ${s}`)
    }
    if (ts.isJsxAttribute(node) && TEXT_ATTRIBUTES.has(node.name.getText(file))) {
      const init = node.initializer
      const values = !init ? [] : ts.isStringLiteral(init) ? [init.text] : ts.isJsxExpression(init) ? literalsIn(init.expression) : []
      for (const s of values) if (hasLetters(s)) found.push(`${node.name.getText(file)}: ${s}`)
    }
    ts.forEachChild(node, visit)
  }
  visit(file)
  return found
}

function componentFiles(): string[] {
  const root = join(__dirname, '..')
  return (readdirSync(root, { recursive: true }) as string[])
    .map((f) => join(root, f))
    .filter((f) => f.endsWith('.tsx') && !f.endsWith('.test.tsx'))
    .filter((f) => {
      const rel = relative(root, f).split(sep)
      return !['i18n', 'acceptance'].includes(rel[0] ?? '') && !(rel[0] === 'api' && rel[1] === 'fixtures')
    })
}

describe('AC-5 no hard-coded strings', () => {
  it('AC-5 the scanner flags text, attribute strings and string children (self-check)', () => {
    expect(hardCodedStrings('const A = () => <p>Hello there</p>')).toHaveLength(1)
    expect(hardCodedStrings('const A = () => <p>{"Hello"}</p>')).toHaveLength(1)
    expect(hardCodedStrings('const A = () => <p>{ok ? "Open" : "Shut"}</p>')).toHaveLength(2)
    expect(hardCodedStrings('const A = () => <button aria-label="Close" />')).toHaveLength(1)
    expect(hardCodedStrings('const A = () => <img alt={"Logo"} title="Tiền Về" placeholder={`Tìm`} />')).toHaveLength(3)
    expect(hardCodedStrings('const A = () => <input placeholder={ok ? "a b" : t.x} />')).toHaveLength(1)
  })

  it('AC-5 the scanner leaves alone dictionary values, class names, ids, punctuation and numbers', () => {
    expect(
      hardCodedStrings(
        'const A = () => <div className="p-2 flex" id="x" role="table" data-k="abc"><b>{t.title}</b>{" "}<i>{1}</i>·<span aria-label={t.a} title={name}>—</span></div>',
      ),
    ).toEqual([])
  })

  it('AC-5 no component under src has JSX text or a string-literal text attribute', () => {
    const files = componentFiles()
    expect(files.length).toBeGreaterThan(0)
    const problems = files.flatMap((f) =>
      hardCodedStrings(readFileSync(f, 'utf8'), f).map((p) => `${relative(join(__dirname, '..'), f)} -> ${p}`),
    )
    expect(problems).toEqual([])
  })
})
