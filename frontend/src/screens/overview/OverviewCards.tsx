import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { ExposureBreakdown, MerchantOverview } from '../../api/types'
import { Button } from '../../components/Button'
import { LabelChip, Money, labelledParts, moneyText } from '../../components/Money'
import { Bar } from '../../components/Skeleton'
import { interpolate, useT } from '../../i18n'
import type { Loaded } from '../shared/useLoad'

type Key = 'earned' | 'received' | 'owed' | 'held'

/**
 * What a figure is made of when some of it rests on something other than the contract, as rows under a rule: the
 * contract's part first on the lead card ("of which" on the others), then each labelled part with its tag.
 */
// While the lead card spans the row (a container from 40 to 80 rem), its parts stand in a column to the right of the figure.
const BESIDE = '@min-[40rem]:@max-[80rem]:mt-0 @min-[40rem]:@max-[80rem]:border-t-0 @min-[40rem]:@max-[80rem]:border-l @min-[40rem]:@max-[80rem]:pt-0 @min-[40rem]:@max-[80rem]:pl-6' 

function Composition({ parts, withContract }: { parts: ExposureBreakdown; withContract: boolean }) {
  const { t } = useT()
  const c = t.overview.cards
  const labelled = labelledParts(parts)
  if (labelled.length === 0) return null
  // Label and amount share a baseline: the note's words are smaller than the amount. In a narrow card an amount that does
  // not fit beside its label goes under it, still on the right, instead of running out of the card.
  const row = 'flex flex-wrap items-baseline justify-between gap-x-3'
  return (
    <div className={`mt-3 border-t border-rule pt-2 ${withContract ? BESIDE : ''}`}>
      <p className="sr-only">{c.composition}</p>
      {/* "Of which" heads the rows on its own line, so every row is just an amount and its tag, aligned right. */}
      {!withContract && <p className="m-0 mb-0.5 text-[0.8125rem] leading-5 text-muted">{c.within}</p>}
      <dl className="m-0 flex flex-col gap-1 text-[0.8125rem] leading-5">
        {withContract && (
          <div className={row}>
            <dt className="text-muted">{c.contractual}</dt>
            <dd className="m-0 ml-auto font-medium">
              <Money vnd={parts.contractualVnd} />
            </dd>
          </div>
        )}
        {labelled.map((part) => (
          // A part reads like the line above it: its note where the term goes, its amount on the right.
          <div key={part.label} className={row}>
            <dt>
              <LabelChip label={part.label} />
            </dt>
            <dd className="m-0 ml-auto min-w-0 font-medium">
              <Money vnd={part.vnd} />
            </dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/** An amount that stays on one line inside a sentence. */
const unbroken = (vnd: number) => moneyText(vnd).replace(' ', '\u00a0')

/**
 * The four totals as four cards of one build: the title, the figure, two lines about it, and, when part of it is
 * labelled, what it is made of under a rule, so the rules line up across the row. The money still owed leads: wider,
 * edged in the accent, with a link worded as navigation. No figure is a link: what a figure sums and what a list
 * shows differ in scope.
 */
export function OverviewCards({ overview, retry, merchantId }: { overview: Loaded<MerchantOverview>; retry: () => void; merchantId: string }) {
  const { t } = useT()
  const cards = t.overview.cards
  const base = `/merchants/${encodeURIComponent(merchantId)}`

  const value = (key: Key): ReactNode => {
    if (overview.status === 'loading') return <Bar className={key === 'owed' ? 'h-8 w-40' : 'h-7 w-28'} />
    if (overview.status === 'error')
      return (
        <span className="block text-sm font-normal text-danger">
          {cards.error}
          <span className="block">{t.common.errors[overview.code]}</span>
        </span>
      )
    const data = overview.data
    const vnd = key === 'earned' ? data.earnedVnd : key === 'received' ? data.receivedVnd : key === 'owed' ? data.owed.totalVnd : data.held.totalVnd
    return <Money vnd={vnd} />
  }
  const parts = (key: Key): ExposureBreakdown | null => {
    if (overview.status !== 'ready') return null
    return key === 'owed' ? overview.data.owed : key === 'earned' ? overview.data.earnedParts : key === 'held' ? overview.data.held : null
  }
  const note = (key: Key): string => (key === 'held' && overview.status === 'ready' && overview.data.held.totalVnd === 0 ? cards.heldNone : cards[key].sub)

  const card = (key: Key) => {
    const lead = key === 'owed'
    const p = parts(key)
    return (
      <article
        key={key}
        className={`flex min-w-0 flex-col rounded-card border bg-sheet px-4 py-3.5 @min-[80rem]:px-5 ${lead ? 'border-accent-edge @min-[40rem]:col-span-3 @min-[80rem]:col-span-1' : 'border-rule'}`}
      >
        <div className="flex items-baseline justify-between gap-3">
          <h2 className={`m-0 font-sans text-[0.8125rem] leading-[1.125rem] ${lead ? 'font-semibold text-text' : 'font-medium text-muted'}`}>{cards[key].title}</h2>
          {lead && overview.status === 'ready' && (
            <Link to={`${base}/work`} className="whitespace-nowrap text-[0.8125rem] font-medium text-brand underline underline-offset-2 hover:no-underline">
              {cards.seeOpen}
            </Link>
          )}
        </div>
        <div className={lead ? '@min-[40rem]:@max-[80rem]:grid @min-[40rem]:@max-[80rem]:grid-cols-2 @min-[40rem]:@max-[80rem]:items-start @min-[40rem]:@max-[80rem]:gap-6' : undefined}>
          <div>
            {/* The money still owed leads: its figure is the largest on the page. Its line keeps its height while the figure loads. */}
            <div className={`tnum mt-1.5 font-display font-semibold ${lead ? 'min-h-9 text-[1.75rem] leading-9' : 'min-h-8 text-[1.5rem] leading-8'}`}>{value(key)}</div>
            <div className="mt-1 min-h-9 text-[0.8125rem] leading-[1.125rem] text-muted">
              {overview.status === 'error' ? <Button onClick={retry}>{t.common.retry}</Button> : note(key)}
            </div>
          </div>
          {p && <Composition parts={p} withContract={lead} />}
        </div>
      </article>
    )
  }

  // The figures of the cards and of the money not yet due, put side by side; whether they tie is the API's word.
  const tie = overview.status === 'ready' ? overview.data : null
  const tieLine =
    tie &&
    (tie.tiesOut
      ? interpolate(cards.tieOut, {
          due: unbroken(tie.earnedVnd),
          received: unbroken(tie.receivedVnd),
          owed: unbroken(tie.owed.totalVnd),
          notDue: unbroken(tie.piles.onTheWay.amountVnd),
          held: unbroken(tie.held.totalVnd),
        })
      : cards.tieOutFails)

  return (
    <div className="@container mb-4">
    <section aria-label={t.overview.cardsLabel} className="grid grid-cols-1 gap-4 @min-[40rem]:grid-cols-3 @min-[80rem]:grid-cols-[minmax(0,1.35fr)_repeat(3,minmax(0,1fr))]">
      {overview.status === 'loading' && (
        <p role="status" className="sr-only">
          {t.overview.loading}
        </p>
      )}
      {(['owed', 'earned', 'received', 'held'] as const).map(card)}
    </section>
    {/* The line keeps the height its sentence takes at this width while the figures load. */}
    <p className={`tnum m-0 mt-1.5 min-h-[3.375rem] @min-[28rem]:min-h-[2.25rem] @min-[50rem]:min-h-[1.125rem] text-xs leading-[1.125rem] ${tie && !tie.tiesOut ? 'text-danger' : 'text-muted'}`}>{tieLine}</p>
    </div>
  )
}
