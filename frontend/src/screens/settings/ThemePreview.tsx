/** A miniature of the app frame (side bar, header, two cards) painted in the palette named by `mode`, whatever the page uses. */
function Frame({ mode }: { mode: 'light' | 'dark' }) {
  return (
    <span data-preview={mode} aria-hidden="true" className="flex h-full w-full bg-page">
      <span className="flex w-1/4 flex-col gap-1 border-r border-rule bg-sheet p-1.5">
        <span className="h-1.5 w-3/4 rounded-full bg-brand" />
        <span className="mt-1 h-1 w-full rounded-full bg-accent-soft" />
        <span className="h-1 w-4/5 rounded-full bg-rule" />
        <span className="h-1 w-3/5 rounded-full bg-rule" />
      </span>
      <span className="flex flex-1 flex-col gap-1.5 p-1.5">
        <span className="h-1.5 w-1/2 rounded-full bg-text" />
        <span className="flex gap-1.5">
          <span className="flex flex-1 flex-col gap-1 rounded-sm border border-rule bg-sheet p-1">
            <span className="size-1.5 rounded-full bg-amber" />
            <span className="h-1 w-3/4 rounded-full bg-muted" />
          </span>
          <span className="flex flex-1 flex-col gap-1 rounded-sm border border-rule bg-sheet p-1">
            <span className="size-1.5 rounded-full bg-accent" />
            <span className="h-1 w-2/3 rounded-full bg-muted" />
          </span>
        </span>
        <span className="h-1 w-full rounded-full bg-rule" />
        <span className="h-1 w-5/6 rounded-full bg-rule" />
      </span>
    </span>
  )
}

/** The picture on a colour-mode card. System is split down the middle: light on the left, dark on the right. */
export function ThemePreview({ mode }: { mode: 'light' | 'dark' | 'system' }) {
  return (
    <span className="relative block h-[4.5rem] overflow-hidden rounded-control border border-rule">
      {mode === 'system' ? (
        <>
          <Frame mode="light" />
          <span className="absolute inset-0 [clip-path:inset(0_0_0_50%)]">
            <Frame mode="dark" />
          </span>
        </>
      ) : (
        <Frame mode={mode} />
      )}
    </span>
  )
}
