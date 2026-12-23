// UI AC-34 to AC-38: the design deliverable (deliverable 5) is in the repository, and what it names exists.
// These read files only. They do not render anything and do not need a browser.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const ROOT = resolve(__dirname, '..', '..', '..')
const DESIGN = resolve(ROOT, 'docs', 'design')
const IMAGES = resolve(DESIGN, 'images')
const MOCKUP = resolve(DESIGN, 'ui-mockup.md')
const README = resolve(DESIGN, 'README.md')
const OVERVIEW_COPY = 'mockup-overview.png'
const MAX_BYTES = 409_600

const read = (path: string): string => (existsSync(path) ? readFileSync(path, 'utf8') : '')

/** The screens of design.md section 2, one `wf-<stem>.svg` each. */
const SCREENS = [
  'sign-in',
  'overview',
  'orders',
  'case-summary',
  'case-evidence',
  'case-investigation',
  'case-proposal',
  'work',
  'watching',
  'proposals',
  'channels-measures',
  'channels-advice',
  'channels-sharing',
  'bank',
] as const
/** Slices S1 to S4 are never cut, so these must be built. The channel screens (S5) may be cut and then named as not built. */
const MUST_BE_BUILT = SCREENS.filter((s) => !s.startsWith('channels-'))

/** The image paths a markdown file names: `![](x.png)`, `[](x.svg)`, `<img src="x.png">` and backticked paths. */
function imagePaths(markdown: string): string[] {
  const found = new Set<string>()
  const patterns = [/\]\(([^)\s]+\.(?:png|svg))(?:\s+"[^"]*")?\)/g, /src="([^"]+\.(?:png|svg))"/g, /`([^`\s]+\.(?:png|svg))`/g]
  for (const re of patterns) for (const m of markdown.matchAll(re)) found.add(m[1]!)
  return [...found].filter((p) => !/^https?:/.test(p))
}
/** A path named in a document is read from that document's folder, or from the repository root. */
function resolves(docPath: string, named: string): boolean {
  return existsSync(resolve(dirname(docPath), named)) || existsSync(resolve(ROOT, named))
}

/** The document cut at its headings: each section keeps its heading line. */
function sections(markdown: string): string[] {
  return markdown.split(/^(?=#{1,4} )/m).filter((s) => s.trim() !== '')
}

function pngSize(path: string): { width: number; height: number } {
  const bytes = readFileSync(path)
  const signature = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]
  if (bytes.length < 24 || !signature.every((b, i) => bytes[i] === b)) throw new Error(`${path} is not a PNG`)
  return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) }
}

describe('UI AC-34 the documents and the images they name exist', () => {
  it('UI AC-34 ui-mockup.md, the README and the overview mockup copy are in docs/design', () => {
    expect(existsSync(MOCKUP), 'docs/design/ui-mockup.md').toBe(true)
    expect(existsSync(README), 'docs/design/README.md').toBe(true)
    expect(existsSync(resolve(IMAGES, OVERVIEW_COPY)), 'docs/design/images/mockup-overview.png').toBe(true)
  })

  for (const [name, path] of [
    ['ui-mockup.md', MOCKUP],
    ['README.md', README],
  ] as const) {
    it(`UI AC-34 every image path ${name} names exists`, () => {
      const named = imagePaths(read(path))
      expect(named.length, `${name} names at least one image`).toBeGreaterThan(0)
      expect(named.filter((p) => !resolves(path, p))).toEqual([])
    })
  }

  it('UI AC-34 the files named are the ones under docs/design/images, not copies elsewhere', () => {
    const named = [...imagePaths(read(MOCKUP)), ...imagePaths(read(README))]
    expect(named.filter((p) => !/(^|\/)images\/[^/]+$/.test(p))).toEqual([])
  })
})

describe('UI AC-35 a section, a wireframe and an English screenshot for every built screen', () => {
  const mockup = read(MOCKUP)
  const parts = sections(mockup)
  const sectionWith = (needle: string) => parts.find((s) => s.includes(needle))

  for (const stem of SCREENS) {
    it(`UI AC-35 ${stem}: built with wf-${stem}.svg and shot-${stem}-en.png, or named as not built with no image`, () => {
      const wf = `wf-${stem}.svg`
      const shot = `shot-${stem}-en.png`
      const section = sectionWith(wf)
      if (section) {
        expect(section, `the section of ${stem} names its screenshot`).toContain(shot)
        expect(existsSync(resolve(IMAGES, wf)), wf).toBe(true)
        expect(existsSync(resolve(IMAGES, shot)), shot).toBe(true)
        expect(section).not.toMatch(/not built/i)
        return
      }
      expect(MUST_BE_BUILT as readonly string[], `${stem} is part of slices S1 to S4 and must be built`).not.toContain(stem)
      const lines = mockup.split('\n').filter((l) => l.includes(stem) && /not built/i.test(l))
      expect(lines.length, `${stem} is named as "not built"`).toBeGreaterThan(0)
      expect(mockup).not.toContain(shot)
      expect(existsSync(resolve(IMAGES, wf)), `${wf} must not exist`).toBe(false)
      expect(existsSync(resolve(IMAGES, shot)), `${shot} must not exist`).toBe(false)
    })
  }

  it('UI AC-35 the two Vietnamese screenshots exist and ui-mockup.md names them', () => {
    for (const file of ['shot-overview-vi.png', 'shot-case-summary-vi.png']) {
      expect(existsSync(resolve(IMAGES, file)), file).toBe(true)
      expect(mockup, `ui-mockup.md names ${file}`).toContain(file)
    }
  })

  it('UI AC-35 the wireframes are SVG with a 1440 x 900 viewBox', () => {
    const wireframes = existsSync(IMAGES) ? readdirSync(IMAGES).filter((f) => /^wf-.*\.svg$/.test(f)) : []
    expect(wireframes.length).toBeGreaterThan(0)
    for (const f of wireframes) expect(read(resolve(IMAGES, f)), f).toMatch(/viewBox="0 0 1440 900"/)
  })

  it('UI AC-35 the journeys 1 to 4 and the edge case each have at least one step image, named journey-<n>-<step>.png', () => {
    const files = existsSync(IMAGES) ? readdirSync(IMAGES).filter((f) => f.startsWith('journey-')) : []
    expect(files.filter((f) => !/^journey-(?:[1-4]|edge)-[a-z0-9-]+\.png$/.test(f))).toEqual([])
    for (const n of ['1', '2', '3', '4', 'edge']) expect(files.some((f) => f.startsWith(`journey-${n}-`)), `journey ${n}`).toBe(true)
  })
})

describe('UI AC-36 image size and dimensions', () => {
  const files = () => (existsSync(IMAGES) ? readdirSync(IMAGES) : [])

  it('UI AC-36 the images folder has files', () => {
    expect(files().length).toBeGreaterThan(0)
  })

  it('UI AC-36 no file in docs/design/images is over 409,600 bytes', () => {
    const big = files()
      .map((f) => ({ f, bytes: statSync(resolve(IMAGES, f)).size }))
      .filter((x) => x.bytes > MAX_BYTES)
    expect(big).toEqual([])
  })

  it('UI AC-36 every screenshot is 1440 wide and at least 900 high; the letter is cut out on its own', () => {
    const pngs = files().filter((f) => f.endsWith('.png') && f !== OVERVIEW_COPY && f !== 'journey-1-letter.png')
    expect(pngs.length).toBeGreaterThan(0)
    const wrong = pngs.map((f) => ({ f, ...pngSize(resolve(IMAGES, f)) })).filter((x) => x.width !== 1440 || x.height < 900)
    expect(wrong).toEqual([])
  })

  it('UI AC-36 mockup-overview.png is a PNG', () => {
    expect(() => pngSize(resolve(IMAGES, OVERVIEW_COPY))).not.toThrow()
  })
})

describe('UI AC-37 the retake tool', () => {
  const pkg = JSON.parse(read(resolve(ROOT, 'frontend', 'package.json')) || '{}') as { scripts?: Record<string, string> }
  const specDir = resolve(ROOT, 'frontend', 'e2e-docs')
  const specFiles = () => (existsSync(specDir) ? readdirSync(specDir).filter((f) => /\.(ts|tsx)$/.test(f)) : [])

  it('UI AC-37 frontend/package.json has the script shots:docs, and it runs the docs Playwright config', () => {
    expect(pkg.scripts?.['shots:docs']).toBeTruthy()
    expect(pkg.scripts!['shots:docs']).toMatch(/playwright/)
    expect(pkg.scripts!['shots:docs']).toMatch(/playwright\.docs\.config\.ts/)
  })

  it('UI AC-37 the docs config and the spec exist, at 1440 x 900 and device scale 1', () => {
    const config = read(resolve(ROOT, 'frontend', 'playwright.docs.config.ts'))
    expect(config, 'frontend/playwright.docs.config.ts').not.toBe('')
    expect(config).toMatch(/\b1440\b/)
    expect(config).toMatch(/\b900\b/)
    expect(config).toMatch(/deviceScaleFactor:\s*1\b/)
    expect(specFiles()).toContain('screens.spec.ts')
  })

  it('UI AC-37 the spec signs in only users of the mini set: it names MCH-A, MCH-B or MCH-C and no MCH-0 merchant id', () => {
    const text = specFiles()
      .map((f) => read(resolve(specDir, f)))
      .join('\n')
    expect(text).toMatch(/MCH-[ABC]\b/)
    expect(text).not.toMatch(/MCH-0/)
    expect(text).not.toMatch(/MCH-\d{3}/)
  })

  it('UI AC-37 the command is documented in docs/design/README.md', () => {
    expect(read(README)).toContain('shots:docs')
  })
})

describe('UI AC-38 the pointers', () => {
  it('UI AC-38 the README deliverable row 5 points to docs/design/ui-mockup.md', () => {
    const row = read(resolve(ROOT, 'README.md'))
      .split('\n')
      .find((l) => /^\|\s*5\s*\|/.test(l))
    expect(row, 'a table row starting with "| 5 |"').toBeTruthy()
    expect(row).toContain('docs/design/ui-mockup.md')
    expect(row).not.toMatch(/not in the repository yet/i)
  })

  it('UI AC-38 RTM-45 says built and names the document', () => {
    const row = read(resolve(ROOT, 'docs', 'requirements', 'rtm.md'))
      .split('\n')
      .find((l) => l.startsWith('| RTM-45 '))
    expect(row, 'the RTM-45 row').toBeTruthy()
    expect(row).toContain('ui-mockup.md')
    expect(row).toMatch(/\bBuilt\b/)
    expect(row).not.toMatch(/\bPlanned\b/)
  })

  const storyline = read(resolve(ROOT, 'docs', 'business', 'slide-storyline.md'))
  for (const n of [3, 5, 8]) {
    it(`UI AC-38 the storyline names an image of docs/design/images for slide ${n}, and the file exists`, () => {
      const section = storyline.split(/^(?=## Slide )/m).find((s) => s.startsWith(`## Slide ${n}\n`))
      expect(section, `the section of slide ${n}`).toBeTruthy()
      const named = [...section!.matchAll(/([\w./-]*images\/[\w-]+\.png)/g)].map((m) => m[1]!)
      expect(named.length, `an image path in slide ${n}`).toBeGreaterThan(0)
      for (const p of named) expect(resolves(resolve(ROOT, 'docs', 'business', 'slide-storyline.md'), p), p).toBe(true)
    })
  }
})
