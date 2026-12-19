import { useT, type Language } from '../i18n'

export function LanguageSwitch() {
  const { t, lang, setLang } = useT()
  const options: { code: Language; text: string; name: string }[] = [
    { code: 'vi', text: t.common.language.vi, name: t.common.language.switchToVi },
    { code: 'en', text: t.common.language.en, name: t.common.language.switchToEn },
  ]
  return (
    <div role="group" aria-label={t.common.language.label} className="inline-flex h-8 overflow-hidden rounded-control border border-rule-strong bg-sheet">
      {options.map((o) => (
        <button
          key={o.code}
          type="button"
          aria-current={lang === o.code ? 'true' : undefined}
          aria-label={o.name}
          onClick={() => setLang(o.code)}
          className={`min-w-7 px-2.5 text-xs transition-colors duration-150 ${lang === o.code ? 'bg-brand font-semibold text-on-brand' : 'bg-sheet font-medium text-muted hover:bg-tint'}`}
        >
          {o.text}
        </button>
      ))}
    </div>
  )
}
