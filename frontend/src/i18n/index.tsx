import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { en } from './en'
import { vi } from './vi'

export type Language = 'vi' | 'en'
export type Dictionary = typeof vi

export const dictionaries: Record<Language, Dictionary> = { vi, en }

interface LanguageState {
  lang: Language
  setLang: (lang: Language) => void
}

const LanguageContext = createContext<LanguageState | null>(null)

const STORAGE_KEY = 'revia.language'

/** The language the reader chose before, or `null` when none is stored, the value is not a language, or storage is closed. */
function storedLanguage(): Language | null {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    return stored === 'vi' || stored === 'en' ? stored : null
  } catch {
    return null
  }
}

let settling: number | undefined

/**
 * For a moment after the language changes, the words fade up (`lang-switching` in index.css) instead of jumping. The
 * choice itself takes effect at once: a control that shows it (a radio in Settings) never shows the old one meanwhile.
 */
function easeWords() {
  const html = document.documentElement
  html.classList.remove('lang-switching')
  // Read layout so the animation starts again when the language changes twice in a row.
  void html.offsetWidth
  html.classList.add('lang-switching')
  window.clearTimeout(settling)
  settling = window.setTimeout(() => html.classList.remove('lang-switching'), 260)
}

/** The language starts as the one given, else the one the reader chose last time, else Vietnamese. */
export function LanguageProvider({
  initialLanguage,
  children,
}: {
  initialLanguage?: Language
  children: ReactNode
}) {
  const [lang, setLanguage] = useState<Language>(() => initialLanguage ?? storedLanguage() ?? 'vi')
  const setLang = useCallback((next: Language) => {
    setLanguage(next)
    easeWords()
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // Storage is closed (a private window): the choice holds until the page is reloaded.
    }
  }, [])
  // A choice made in another tab of this browser reaches this one.
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key !== STORAGE_KEY && e.key !== null) return
      const stored = storedLanguage()
      if (stored) setLanguage(stored)
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])
  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])
  const value = useMemo(() => ({ lang, setLang }), [lang, setLang])
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

/** The dictionary of the current language, and the switch. */
/** The singular text for exactly one, the other text for any other count (English plurals; Vietnamese gives both the same). */
export function counted(n: number, one: string, many: string, values: Record<string, string | number> = {}): string {
  return interpolate(n === 1 ? one : many, { n, ...values })
}

export function useT(): { t: Dictionary; lang: Language; setLang: (lang: Language) => void } {
  const state = useContext(LanguageContext)
  if (!state) throw new Error('useT must be used inside LanguageProvider')
  return { t: dictionaries[state.lang], lang: state.lang, setLang: state.setLang }
}

/** Fills `{name}` placeholders in a dictionary string. */
export function interpolate(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in values ? String(values[key]) : match,
  )
}
