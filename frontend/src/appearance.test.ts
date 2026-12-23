// Colour mode and text size: what is stored, what the page carries, how "System" follows the device.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import {
  getAppearance,
  resetAppearance,
  setTextSize,
  setTheme,
  startAppearance,
  syncAppearance,
  TEXT_SIZE_KEY,
  THEME_KEY,
} from './appearance'

/** A stand-in for the device's colour preference that the test can flip. */
function fakeDevice(initiallyDark: boolean) {
  let dark = initiallyDark
  const listeners = new Set<() => void>()
  window.matchMedia = ((query: string) => ({
    media: query,
    get matches() {
      return query.includes('dark') ? dark : false
    },
    addEventListener: (_: string, fn: () => void) => listeners.add(fn),
    removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
  })) as unknown as typeof window.matchMedia
  return {
    flip(to: boolean) {
      dark = to
      listeners.forEach((fn) => fn())
    },
    listeners,
  }
}

const html = document.documentElement
const themeColor = () => document.querySelector('meta[name="theme-color"]')?.getAttribute('content')

beforeEach(() => {
  localStorage.clear()
  html.removeAttribute('data-theme')
  html.removeAttribute('data-text-size')
  document.head.innerHTML = '<meta name="theme-color" content="#024a3f">'
  syncAppearance()
})

afterEach(() => {
  localStorage.clear()
})

describe('defaults and storage', () => {
  it('starts on System and the default text size when nothing is stored', () => {
    fakeDevice(false)
    syncAppearance()
    expect(getAppearance()).toMatchObject({ theme: 'system', textSize: 'default', resolved: 'light' })
  })

  it('writes a choice under revia.theme and revia.textSize and puts it on the page', () => {
    fakeDevice(false)
    setTheme('dark')
    setTextSize('xlarge')
    expect(localStorage.getItem(THEME_KEY)).toBe('dark')
    expect(localStorage.getItem(TEXT_SIZE_KEY)).toBe('xlarge')
    expect(THEME_KEY).toBe('revia.theme')
    expect(TEXT_SIZE_KEY).toBe('revia.textSize')
    expect(html.dataset.theme).toBe('dark')
    expect(html.dataset.textSize).toBe('xlarge')
  })

  it('ignores a stored value it does not know', () => {
    fakeDevice(false)
    localStorage.setItem(THEME_KEY, 'purple')
    localStorage.setItem(TEXT_SIZE_KEY, 'huge')
    syncAppearance()
    expect(getAppearance()).toMatchObject({ theme: 'system', textSize: 'default' })
  })

  it('keeps working when storage is closed', () => {
    fakeDevice(false)
    const original = Storage.prototype.setItem
    Storage.prototype.setItem = () => {
      throw new Error('closed')
    }
    try {
      setTheme('dark')
      expect(html.dataset.theme).toBe('dark')
    } finally {
      Storage.prototype.setItem = original
    }
  })

  it('does not store the System choice as a different value: it is the absence of a choice or the word system', () => {
    fakeDevice(true)
    setTheme('dark')
    setTheme('system')
    expect(localStorage.getItem(THEME_KEY)).toBe('system')
    expect(html.dataset.theme).toBe('dark')
  })
})

describe('System follows the device', () => {
  it('resolves to the device preference and changes with it while the page is open', () => {
    const device = fakeDevice(false)
    syncAppearance()
    const stop = startAppearance()
    expect(html.dataset.theme).toBe('light')
    device.flip(true)
    expect(html.dataset.theme).toBe('dark')
    expect(getAppearance().resolved).toBe('dark')
    device.flip(false)
    expect(html.dataset.theme).toBe('light')
    stop()
    expect(device.listeners.size).toBe(0)
  })

  it('does not follow the device once Light or Dark is chosen', () => {
    const device = fakeDevice(false)
    const stop = startAppearance()
    setTheme('light')
    device.flip(true)
    expect(html.dataset.theme).toBe('light')
    setTheme('dark')
    device.flip(false)
    expect(html.dataset.theme).toBe('dark')
    stop()
  })

  it('keeps a chosen Light or Dark when the device changes while storage is closed', () => {
    const device = fakeDevice(false)
    const stop = startAppearance()
    const original = Storage.prototype.setItem
    Storage.prototype.setItem = () => {
      throw new Error('closed')
    }
    try {
      setTheme('dark')
      device.flip(true)
      device.flip(false)
      expect(html.dataset.theme).toBe('dark')
      expect(getAppearance().theme).toBe('dark')
    } finally {
      Storage.prototype.setItem = original
      stop()
    }
  })

  it('takes a choice made in another tab', () => {
    fakeDevice(false)
    const stop = startAppearance()
    localStorage.setItem(THEME_KEY, 'dark')
    window.dispatchEvent(new StorageEvent('storage', { key: THEME_KEY, newValue: 'dark' }))
    expect(html.dataset.theme).toBe('dark')
    stop()
  })
})

describe('the colour of the browser bar', () => {
  it('matches the theme in use', () => {
    fakeDevice(false)
    setTheme('light')
    const light = themeColor()
    setTheme('dark')
    const dark = themeColor()
    expect(light).toBe('#024a3f')
    expect(dark).not.toBe(light)
  })
})

describe('reset', () => {
  it('returns colour mode and text size to their defaults, and leaves the language alone', () => {
    fakeDevice(false)
    localStorage.setItem('revia.language', 'en')
    setTheme('dark')
    setTextSize('large')
    resetAppearance()
    expect(getAppearance()).toMatchObject({ theme: 'system', textSize: 'default', resolved: 'light' })
    expect(html.dataset.textSize).toBe('default')
    expect(localStorage.getItem('revia.language')).toBe('en')
  })
})

describe('the script that runs before the first paint', () => {
  const page = readFileSync(resolve(__dirname, '..', 'index.html'), 'utf8')
  const script = /<script>([\s\S]*?)<\/script>/.exec(page)?.[1] ?? ''

  it('is an inline script in the head, before the app script', () => {
    expect(script.length).toBeGreaterThan(0)
    expect(page.indexOf(script)).toBeLessThan(page.indexOf('src="/src/main.tsx"'))
  })

  const cases: [string, string | null, string | null, boolean, string, string][] = [
    ['nothing stored, light device', null, null, false, 'light', 'default'],
    ['nothing stored, dark device', null, null, true, 'dark', 'default'],
    ['dark stored, light device', 'dark', 'large', false, 'dark', 'large'],
    ['light stored, dark device', 'light', 'small', true, 'light', 'small'],
    ['system stored, dark device', 'system', 'xlarge', true, 'dark', 'xlarge'],
    ['unknown values', 'x', 'y', false, 'light', 'default'],
  ]
  for (const [name, theme, size, deviceDark, wantTheme, wantSize] of cases) {
    it(`sets the page as the app would: ${name}`, () => {
      fakeDevice(deviceDark)
      localStorage.clear()
      if (theme) localStorage.setItem(THEME_KEY, theme)
      if (size) localStorage.setItem(TEXT_SIZE_KEY, size)
      html.removeAttribute('data-theme')
      html.removeAttribute('data-text-size')
      new Function(script)()
      expect(html.dataset.theme).toBe(wantTheme)
      expect(html.dataset.textSize).toBe(wantSize)
      const early = themeColor()
      syncAppearance()
      expect(html.dataset.theme).toBe(wantTheme)
      expect(themeColor(), 'same browser bar colour as the app sets').toBe(early)
    })
  }

  it('does not throw when storage is closed', () => {
    fakeDevice(true)
    const original = Storage.prototype.getItem
    Storage.prototype.getItem = () => {
      throw new Error('closed')
    }
    try {
      expect(() => new Function(script)()).not.toThrow()
      expect(html.dataset.theme).toBe('dark')
    } finally {
      Storage.prototype.getItem = original
    }
  })

  it('paints the page in the dark page colour of the stylesheet, so the first frame is not white', () => {
    const rule = /html\[data-theme='dark'\]\s*\{[^}]*background:\s*(#[0-9a-f]{6})/i.exec(page)
    const css = readFileSync(resolve(__dirname, 'index.css'), 'utf8')
    const dark = /\[data-theme='dark'\][\s\S]*?--color-page:\s*(#[0-9a-f]{6})/i.exec(css)
    expect(rule?.[1]).toBeDefined()
    expect(rule![1]!.toLowerCase()).toBe(dark![1]!.toLowerCase())
  })

  it('is small', () => {
    expect(script.length).toBeLessThan(1500)
  })
})
