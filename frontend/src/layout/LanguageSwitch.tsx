import { useT, type Language } from '../i18n'

/** A quiet text switch, "Tiếng Việt · English": the one language control outside Settings, for the sign-in page. */
export function LanguageSwitch() {
  const { t, lang, setLang } = useT()
  const options: { code: Language; text: string; name: string }[] = [
    { code: 'vi', text: t.common.language.vi, name: t.common.language.switchToVi },
    { code: 'en', text: t.common.language.en, name: t.common.language.switchToEn },
  ]
  return (
    <div role="group" aria-label={t.common.language.label} className="inline-flex items-center gap-1 text-[0.8125rem]">
      {options.map((o, i) => (
        <span key={o.code} className="inline-flex items-center gap-1">
          {i > 0 && <span aria-hidden="true" className="text-muted">·</span>}
          <button
            type="button"
            aria-current={lang === o.code ? 'true' : undefined}
            aria-label={o.name}
            onClick={() => setLang(o.code)}
            className={`min-h-7 rounded-control px-1.5 transition-colors duration-150 hover:bg-tint ${lang === o.code ? 'font-semibold text-text' : 'font-medium text-accent underline'}`}
          >
            {o.text}
          </button>
        </span>
      ))}
    </div>
  )
}
