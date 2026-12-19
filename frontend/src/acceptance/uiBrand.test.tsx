// The REVIA brand: the logo is one image named REVIA, headings use the display font, amber marks the counts.
import { readFileSync, existsSync } from 'node:fs'
import { join } from 'node:path'
import { render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { BrandMark } from '../components/BrandMark'
import { LanguageProvider } from '../i18n'
import { openApp } from './test/contractApi'
import { BASE, OWNER_ID, buildCaseWorld } from './test/caseWorld'
import { navigation } from './test/ui'

const FRONTEND = join(__dirname, '..', '..')
const css = readFileSync(join(__dirname, '..', 'index.css'), 'utf8')
const html = readFileSync(join(FRONTEND, 'index.html'), 'utf8')

describe('brand logo', () => {
  it('is an image named REVIA with no live text beside it', () => {
    const { container } = render(<LanguageProvider><BrandMark /></LanguageProvider>)
    expect(screen.getByRole('img', { name: 'REVIA' })).toBeInTheDocument()
    expect(container.textContent).toBe('')
  })

  it('keeps clear space round it of at least the dot (about a sixth of the height)', () => {
    render(<LanguageProvider><BrandMark /></LanguageProvider>)
    const frame = screen.getByRole('img', { name: 'REVIA' }).parentElement as HTMLElement
    expect(frame.className).toMatch(/\bp-2\b/)
  })
})

describe('brand fonts and tokens', () => {
  it('declares Lexend from a local file with its licence beside it, and a display token', () => {
    expect(css).toMatch(/@font-face\s*{[^}]*font-family:\s*['"]?Lexend['"]?[^}]*Lexend-vi\.woff2/)
    expect(css).toMatch(/--font-display\s*:\s*['"]?Lexend['"]?\s*,/)
    expect(existsSync(join(__dirname, '..', 'assets', 'fonts', 'Lexend-vi.woff2'))).toBe(true)
    expect(readFileSync(join(__dirname, '..', 'assets', 'fonts', 'OFL-Lexend.txt'), 'utf8')).toMatch(/SIL OPEN FONT LICENSE/i)
  })

  it('has the amber token and titles use the display font', () => {
    expect(css).toMatch(/--color-amber\s*:\s*#f0a12e/i)
    expect(css).toMatch(/h1,\s*h2,\s*h3\s*{[^}]*font-family:\s*var\(--font-display\)/)
  })
})

describe('page head', () => {
  it('links the icon set and the manifest and sets the theme colour', () => {
    for (const part of ['rel="icon"', 'favicon.svg', 'apple-touch-icon', 'site.webmanifest', 'name="theme-color" content="#024a3f"']) {
      expect(html).toContain(part)
    }
    for (const file of ['favicon.ico', 'favicon.svg', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png', 'maskable-512.png', 'site.webmanifest']) {
      expect(existsSync(join(FRONTEND, 'public', file)), file).toBe(true)
    }
  })
})

describe('side bar counts', () => {
  it('puts an amber dot before each count and keeps the number as text', async () => {
    await openApp({ path: `${BASE}/proposals`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    await screen.findByRole('heading', { level: 1 })
    const dots = await waitFor(() => {
      const found = navigation().querySelectorAll('[data-count-dot]')
      expect(found.length).toBeGreaterThan(0)
      return [...found]
    })
    for (const dot of dots) {
      expect(dot.className).toMatch(/bg-amber/)
      expect(dot).toHaveAttribute('aria-hidden', 'true')
      expect(dot.parentElement?.textContent ?? '').toMatch(/^\d+$/)
    }
    expect(within(navigation()).getByRole('link', { name: /^Tổng quan$/ })).toBeInTheDocument()
  })
})
