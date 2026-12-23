import { useT } from '../i18n'

/** The first Tab stop: jumps past the navigation to the screen's main area. */
export function SkipLink() {
  const { t } = useT()
  return (
    <a
      href="#main"
      onClick={(e) => {
        e.preventDefault()
        document.getElementById('main')?.focus()
      }}
      className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-control focus:border focus:border-accent focus:bg-sheet focus:px-3 focus:py-2 focus:text-[0.8125rem] focus:font-semibold focus:text-accent"
    >
      {t.shell.skipToContent}
    </a>
  )
}
