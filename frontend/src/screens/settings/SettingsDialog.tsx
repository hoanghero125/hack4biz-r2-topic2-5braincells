import { useState } from 'react'
import { resetAppearance, setTextSize, setTheme, TEXT_SIZES, THEMES, useAppearance } from '../../appearance'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { moneyText } from '../../components/Money'
import { RadioGroup } from '../../components/RadioGroup'
import { dictionaries, interpolate, useT, type Language } from '../../i18n'
import { ThemePreview } from './ThemePreview'

/** The figure on the text-size sample line: a plain amount, with no label because it rests on nothing assumed. */
const SAMPLE_VND = 12_480_000

const LANGUAGES: Language[] = ['vi', 'en']

/**
 * Settings as a large modal dialog over the screen the person is on: one page with the colour mode, the text size
 * and the language. Every change applies at once, behind the dialog, and is kept in this browser.
 */
export function SettingsDialog({ open, onClose, onClosed }: { open: boolean; onClose: () => void; onClosed?: () => void }) {
  const { t } = useT()
  return (
    <Dialog title={t.settings.title} open={open} onClose={onClose} onClosed={onClosed} large={{ closeLabel: t.settings.close }}>
      <Sections />
    </Dialog>
  )
}

/** The settings, on one page. */
function Sections() {
  const { t, lang, setLang } = useT()
  const s = t.settings
  const { theme, textSize } = useAppearance()
  const [message, setMessage] = useState('')

  return (
    <div data-settings-body className="@container h-full min-h-0 min-w-0 overflow-y-auto px-6 pb-5 [scrollbar-gutter:stable] max-sm:px-4">
      <p role="status" aria-live="polite" data-settings-live className="sr-only">
        {message}
      </p>
      <div className="mx-auto max-w-2xl">
        <div className="divide-y divide-rule">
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
          <div className="flex flex-col items-start gap-3 py-4 @xl:flex-row @xl:items-center @xl:justify-between @xl:gap-8">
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
        </div>
        <p className="m-0 mt-2 text-[0.8125rem] text-muted">{s.savedHere}</p>
      </div>
    </div>
  )
}
