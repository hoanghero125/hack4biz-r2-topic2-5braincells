import type { Ref } from 'react'
import { useParams } from 'react-router-dom'
import type { Meta } from '../api/types'
import { formatDate } from '../format'
import { interpolate, useT } from '../i18n'
import { useSession } from '../session'
import { AiNote } from './AiNote'

/**
 * The title of a screen with the AI note at its right, then a context line.
 * A screen that puts its own title on the page (`title` null) fills the two slots: a line above the
 * title row, and the title itself, which then shares its row with the AI note.
 */
export function PageHeader({
  title,
  meta,
  context,
  headingRef,
  crumbRef,
  titleRef,
  notes = true,
}: {
  /** Absent when the screen puts its own title on the page once its data has arrived. */
  title: string | null
  meta: Meta | null
  context?: string
  headingRef?: Ref<HTMLHeadingElement>
  crumbRef?: Ref<HTMLDivElement>
  titleRef?: Ref<HTMLDivElement>
  /** The AI note at the right of the title; a business's pages carry it in the side bar instead. */
  notes?: boolean
}) {
  return (
    // One grid on every page: title and the line under it on the left; the status lines on the right. The title keeps
    // its full width on one line; in a narrow column it is the status lines that wrap, never the title.
    <header className="mb-4 grid items-center gap-x-4 gap-y-1.5 sm:grid-cols-[minmax(max-content,1fr)_minmax(0,max-content)]">
      {title !== null ? (
        <h1 ref={headingRef} tabIndex={-1} className="focus-target m-0 text-xl font-semibold leading-7 sm:text-2xl sm:leading-8">
          {title}
        </h1>
      ) : (
        // The title of a page that names its own (the case file) comes later; its row keeps the height it will have.
        <div ref={titleRef} className="min-h-7 min-w-0 sm:min-h-8" />
      )}
      <div className="min-w-0 sm:max-w-[30rem]">{notes && <AiNote meta={meta} />}</div>
      {/* Zero width, then the full column: a long line wraps inside the column instead of widening it past the page. */}
      <div className="flex min-w-0 flex-wrap items-center sm:w-0 sm:min-w-full">
        {/* A page that has a way back puts it first on the line under the title, so the header has one shape on every page. */}
        {title === null && <div ref={crumbRef} className="flex text-[0.8125rem] leading-[1.125rem] empty:hidden after:whitespace-pre after:text-muted after:content-['_·_']" />}
        {/* It keeps its height while the session loads and the business has no name yet. */}
        <p className="m-0 min-h-[1.125rem] text-[0.8125rem] leading-[1.125rem] text-muted">{context}</p>
      </div>
    </header>
  )
}

/** The header of a merchant screen: its context line names the business and the date the data runs to. */
export function ScreenHeader({
  title,
  crumbRef,
  titleRef,
}: {
  title: string | null
  crumbRef?: Ref<HTMLDivElement>
  titleRef?: Ref<HTMLDivElement>
}) {
  const { t } = useT()
  const { merchantId } = useParams()
  const { merchants, meta } = useSession()
  const tradeName = merchants.find((m) => m.merchantId === merchantId)?.tradeName
  // An address of a business that is not the person's names none.
  const context = tradeName === undefined ? undefined : meta ? interpolate(t.shell.context, { tradeName, date: formatDate(meta.cutoffDate) }) : tradeName
  return <PageHeader title={title} meta={meta} context={context} crumbRef={crumbRef} titleRef={titleRef} notes={false} />
}
