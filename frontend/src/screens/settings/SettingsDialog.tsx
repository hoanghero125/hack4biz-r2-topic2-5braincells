import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { resetAppearance, setTextSize, setTheme, TEXT_SIZES, THEMES, useAppearance } from '../../appearance'
import { Button } from '../../components/Button'
import { moneyText } from '../../components/Money'
import { RadioGroup } from '../../components/RadioGroup'
import { dictionaries, interpolate, useT, type Language } from '../../i18n'
import { useSession } from '../../session'
import { ThemePreview } from './ThemePreview'

/** The figure on the text-size sample line: a plain amount, with no label because it rests on nothing assumed. */
const SAMPLE_VND = 12_480_000

const LANGUAGES: Language[] = ['vi', 'en']

/** Where "Back" goes: the signed-in business's overview, the bank's list, or the chooser. */
function useHome(): string {
  const { user, merchants } = useSession()
  const state = useLocation().state as { merchantId?: string } | null
  if (user?.role === 'BANK_STAFF') return '/bank'
  const id = state?.merchantId ?? merchants[0]?.merchantId
  return id ? `/merchants/${encodeURIComponent(id)}/overview` : '/sign-in'
}

/** Colour mode, text size, language and reset. Every change applies at once and is kept in this browser. */
export function SettingsScreen() {
  const { t, lang, setLang } = useT()
  const s = t.settings
  const { theme, textSize } = useAppearance()
  const [message, setMessage] = useState('')
  const home = useHome()

  return (
    <div className="grid min-w-0 gap-6 md:grid-cols-[11rem_minmax(0,1fr)]">
      <nav aria-label={s.sectionsLabel} className="md:sticky md:top-0 md:self-start">
        <ul className="m-0 flex list-none gap-1 p-0 md:flex-col">
          {(['appearance', 'language'] as const).map((key) => (
            <li key={key}>
              <a href={`#settings-${key}`} className="block rounded-control px-2.5 py-1.5 text-[0.8125rem] font-medium text-text hover:bg-tint">
                {s.sections[key]}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0 max-w-3xl">
        <p className="m-0 mb-3 text-[0.8125rem] leading-[1.125rem]">
          <Link to={home} className="font-medium text-accent hover:underline">
            {s.back}
          </Link>
        </p>
        <p role="status" aria-live="polite" data-settings-live className="sr-only">
          {message}
        </p>
        <section aria-labelledby="settings-appearance" className="divide-y divide-rule rounded-card border border-rule bg-sheet px-4">
          <h2 id="settings-appearance" className="m-0 py-3 text-base font-semibold leading-6">
            {s.sections.appearance}
          </h2>
          <RadioGroup
            variant="cards"
            label={s.theme.label}
            help={s.theme.help}
            value={theme}
            options={THEMES.map((value) => ({ value, label: s.theme.options[value], preview: <ThemePreview mode={value} /> }))}
            onChange={(value) => {
              setTheme(value)
              setMessage(interpolate(s.announce.theme, { value: s.theme.options[value] }))
            }}
          />
          <RadioGroup
            variant="tiles"
            label={s.textSize.label}
            help={s.textSize.help}
            value={textSize}
            options={TEXT_SIZES.map((value) => ({ value, label: s.textSize.options[value] }))}
            onChange={(value) => {
              setTextSize(value)
              setMessage(interpolate(s.announce.textSize, { value: s.textSize.options[value] }))
            }}
            below={
              <div className="mt-3 rounded-control bg-band px-3 py-2.5">
                <p className="m-0 text-xs font-medium text-muted">{s.textSize.sampleLabel}</p>
                <p className="m-0 mt-1 text-sm">{s.textSize.sampleText}</p>
                <p className="tnum m-0 mt-1 font-display text-xl font-semibold leading-7">{moneyText(SAMPLE_VND)}</p>
              </div>
            }
          />
          <div className="flex flex-col items-start gap-3 py-4 xl:flex-row xl:items-center xl:justify-between xl:gap-8">
            <div className="min-w-0">
              <p className="m-0 text-sm font-semibold leading-5">{s.reset.label}</p>
              <p id="settings-reset-help" className="m-0 mt-0.5 text-[0.8125rem] leading-[1.125rem] text-muted">
                {s.reset.help}
              </p>
            </div>
            <Button
              aria-describedby="settings-reset-help"
              onClick={() => {
                resetAppearance()
                setMessage(s.announce.reset)
              }}
            >
              {s.reset.button}
            </Button>
          </div>
        </section>
        <section aria-labelledby="settings-language" className="mt-4 divide-y divide-rule rounded-card border border-rule bg-sheet px-4">
          <h2 id="settings-language" className="m-0 py-3 text-base font-semibold leading-6">
            {s.sections.language}
          </h2>
          <RadioGroup
            variant="rows"
            label={s.language.label}
            help={s.language.help}
            value={lang}
            options={LANGUAGES.map((value) => ({ value, label: t.common.language[value] }))}
            onChange={(value) => {
              setLang(value)
              // The message is read in the language just chosen.
              setMessage(interpolate(dictionaries[value].settings.announce.language, { value: dictionaries[value].common.language[value] }))
            }}
          />
        </section>
        <p className="m-0 mt-3 text-[0.8125rem] text-muted">{s.savedHere}</p>
      </div>
    </div>
  )
}
