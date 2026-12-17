import type { Ref } from 'react'
import { useParams } from 'react-router-dom'
import type { Meta } from '../api/types'
import { formatDate } from '../format'
import { interpolate, useT } from '../i18n'
import { useSession } from '../session'
import { AiNote } from './AiNote'
import { LanguageSwitch } from './LanguageSwitch'

/**
 * The title of a screen with the AI note at its right, then a context line and the language switch.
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
}: {
  /** Absent when the screen puts its own title on the page once its data has arrived. */
  title: string | null
  meta: Meta | null
  context?: string
  headingRef?: Ref<HTMLHeadingElement>
  crumbRef?: Ref<HTMLDivElement>
  titleRef?: Ref<HTMLDivElement>
}) {
  return (
    <header className="mb-4 flex flex-col gap-1.5">
      {title === null && <div ref={crumbRef} />}
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        {title !== null ? (
          <h1 ref={headingRef} tabIndex={-1} className="focus-target m-0 text-xl font-semibold leading-7 sm:text-2xl sm:leading-8">
            {title}
          </h1>
        ) : (
          <div ref={titleRef} className="min-w-0" />
        )}
        <AiNote meta={meta} />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p className="m-0 text-[13px] leading-[18px] text-muted">{context}</p>
        <LanguageSwitch />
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
  const tradeName = merchants.find((m) => m.merchantId === merchantId)?.tradeName ?? t.common.emptyValue
  const context = meta ? interpolate(t.shell.context, { tradeName, date: formatDate(meta.cutoffDate) }) : tradeName
  return <PageHeader title={title} meta={meta} context={context} crumbRef={crumbRef} titleRef={titleRef} />
}
