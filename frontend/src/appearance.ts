import { useSyncExternalStore } from 'react'

export type Theme = 'light' | 'dark' | 'system'
export type TextSize = 'small' | 'default' | 'large' | 'xlarge'
export type Resolved = 'light' | 'dark'

export const THEME_KEY = 'revia.theme'
export const TEXT_SIZE_KEY = 'revia.textSize'

export const THEMES: readonly Theme[] = ['light', 'dark', 'system']
export const TEXT_SIZES: readonly TextSize[] = ['small', 'default', 'large', 'xlarge']

/** The colour of the browser bar for each theme: the brand green on light, the dark page colour on dark. */
const BAR_COLOUR: Record<Resolved, string> = { light: '#024a3f', dark: '#0d1512' }
const DARK_QUERY = '(prefers-color-scheme: dark)'

export interface Appearance {
  theme: Theme
  textSize: TextSize
  /** The theme in use: what System comes to on this device right now. */
  resolved: Resolved
}

function read<T extends string>(key: string, allowed: readonly T[], fallback: T): T {
  try {
    const stored = localStorage.getItem(key)
    return allowed.includes(stored as T) ? (stored as T) : fallback
  } catch {
    return fallback
  }
}

function write(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Storage is closed (a private window): the choice holds until the page is reloaded.
  }
}

function deviceIsDark(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(DARK_QUERY).matches
}

function resolve(theme: Theme): Resolved {
  return theme === 'system' ? (deviceIsDark() ? 'dark' : 'light') : theme
}

let current: Appearance = { theme: 'system', textSize: 'default', resolved: 'light' }
const listeners = new Set<() => void>()

let easing: number | undefined

/** For a moment after the colour mode changes, colours ease across (styled in index.css) instead of jumping. */
function easeColours(html: HTMLElement) {
  html.classList.add('theme-switching')
  window.clearTimeout(easing)
  easing = window.setTimeout(() => html.classList.remove('theme-switching'), 260)
}

function applyToPage({ resolved, textSize }: Appearance) {
  const html = document.documentElement
  if (html.dataset.theme && html.dataset.theme !== resolved) easeColours(html)
  html.dataset.theme = resolved
  html.dataset.textSize = textSize
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', BAR_COLOUR[resolved])
}

function commit(theme: Theme, textSize: TextSize) {
  const next: Appearance = { theme, textSize, resolved: resolve(theme) }
  const same = next.theme === current.theme && next.textSize === current.textSize && next.resolved === current.resolved
  if (!same) current = next
  applyToPage(current)
  if (!same) listeners.forEach((fn) => fn())
}

/** Reads the stored choices and the device again, puts them on the page and tells the listeners. */
export function syncAppearance() {
  commit(read<Theme>(THEME_KEY, THEMES, 'system'), read<TextSize>(TEXT_SIZE_KEY, TEXT_SIZES, 'default'))
}

export function getAppearance(): Appearance {
  return current
}

export function setTheme(theme: Theme) {
  write(THEME_KEY, theme)
  commit(theme, current.textSize)
}

export function setTextSize(size: TextSize) {
  write(TEXT_SIZE_KEY, size)
  commit(current.theme, size)
}

/** Colour mode and text size go back to System and Default. The language is not touched. */
export function resetAppearance() {
  setTheme('system')
  setTextSize('default')
}

/**
 * Applies the stored choices and keeps the page in step: with the device (while the choice is System) and with
 * another tab. Returns the function that stops it.
 */
export function startAppearance(): () => void {
  syncAppearance()
  const list = typeof window.matchMedia === 'function' ? window.matchMedia(DARK_QUERY) : null
  // The device changed: the choice in use stays (storage may be closed and hold nothing), only what System means moves.
  const onChange = () => commit(current.theme, current.textSize)
  const onStorage = (e: StorageEvent) => {
    if (e.key === null || e.key === THEME_KEY || e.key === TEXT_SIZE_KEY) syncAppearance()
  }
  list?.addEventListener('change', onChange)
  window.addEventListener('storage', onStorage)
  return () => {
    list?.removeEventListener('change', onChange)
    window.removeEventListener('storage', onStorage)
  }
}

function subscribe(fn: () => void) {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export function useAppearance(): Appearance {
  return useSyncExternalStore(subscribe, getAppearance, getAppearance)
}
