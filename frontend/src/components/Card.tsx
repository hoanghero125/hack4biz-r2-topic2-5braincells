import { useId, type ReactNode } from 'react'

const bar = "flex items-center gap-2 before:h-4 before:w-[3px] before:rounded-[1px] before:bg-accent before:content-['']"

/** A figure with its title and one line under it. Its title carries no bar: the bar marks sections of a page. */
export function SummaryCard({ title, value, sub, quiet = false }: { title: string; value: ReactNode; sub?: ReactNode; quiet?: boolean }) {
  return (
    <article className={`min-w-0 rounded-card border border-rule bg-sheet p-3 ${quiet ? 'sm:px-4 sm:py-3' : 'sm:px-[1.125rem] sm:py-3.5'}`}>
      <h2 className="m-0 font-sans text-[0.8125rem] font-medium leading-[1.125rem] text-muted">{title}</h2>
      <div className={`mt-1.5 font-display font-semibold ${quiet ? 'text-lg leading-6' : 'text-xl leading-7 sm:text-[1.375rem]'}`}>{value}</div>
      {sub && <div className="mt-1 text-[0.8125rem] leading-[1.125rem] text-muted">{sub}</div>}
    </article>
  )
}

/**
 * A titled block of a screen: title with its accent bar, a note at the right, the content, a footer. `plain` drops the
 * card's own frame, for a block that shares one frame with another.
 */
export function SectionCard({
  title,
  meta,
  children,
  footer,
  plain = false,
}: {
  title: string
  meta?: ReactNode
  children: ReactNode
  footer?: ReactNode
  plain?: boolean
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className={plain ? 'min-w-0' : 'min-w-0 rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5'}>
      <div className="mb-2.5 flex min-h-6 flex-wrap items-center justify-between gap-x-3 gap-y-1.5 sm:flex-nowrap">
        <h2 id={id} className={`${bar} text-sm font-semibold leading-5`}>
          {title}
        </h2>
        {meta && <div className="text-[0.8125rem] text-muted">{meta}</div>}
      </div>
      {children}
      {footer && <div className="flex justify-end px-3 pt-2.5">{footer}</div>}
    </section>
  )
}
