import { useT, type Language } from '../i18n'

export function LanguageSwitch() {
  const { t, lang, setLang } = useT()
  const options: { code: Language; text: string; name: string }[] = [
    { code: 'vi', text: t.common.language.vi, name: t.common.language.switchToVi },
    { code: 'en', text: t.common.language.en, name: t.common.language.switchToEn },
  ]
  return (
    <div role="group" aria-label={t.common.language.label} className="inline-flex overflow-hidden rounded border border-rule-strong bg-sheet">
      {options.map((o) => (
        <button
          key={o.code}
          type="button"
          aria-pressed={lang === o.code}
          aria-label={o.name}
          onClick={() => setLang(o.code)}
          className={`min-h-7 px-2.5 text-[13px] font-medium ${lang === o.code ? 'bg-accent text-white' : 'bg-sheet text-text hover:bg-band'}`}
        >
          {o.text}
        </button>
      ))}
    </div>
  )
}
