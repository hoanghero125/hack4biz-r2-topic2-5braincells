import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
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

export function LanguageProvider({
  initialLanguage = 'vi',
  children,
}: {
  initialLanguage?: Language
  children: ReactNode
}) {
  const [lang, setLang] = useState<Language>(initialLanguage)
  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])
  const value = useMemo(() => ({ lang, setLang }), [lang])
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
